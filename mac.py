"""Everything that talks to macOS itself. The same names as win.py.

The rest of the program works in screen pixels, scaled so that the game is at most 1080 of them tall, which is
the size everything was tuned at. macOS and Tk work in points. _game["scale"] is how many pixels to a point.
"""
import fcntl
import io
import itertools
import os
import re
import subprocess
import threading
import time

import ApplicationServices as AS
import numpy as np
import objc
import Quartz as CG
import Vision
from AppKit import NSApp, NSAppearance, NSImage, NSImageView, NSRunningApplication, NSSound
from Foundation import NSData
from PIL import Image

from paths import DATA

# key codes by position on the keyboard; mouse buttons are negative so they can share the list
Q, E = 12, 14
HELD = (-1, -2, 59, 62, 58, 61, 55, 54)             # mouse buttons, Control, Option, Command
APPS = ("Roblox", "RobloxPlayer")                   # what the game's windows are listed under
_game = {"id": None, "pid": None, "scale": 1.0}
_session = CG.kCGEventSourceStateCombinedSessionState


# ---------- the game's window ----------
def _windows():
    """Everything on screen, front to back: (pid, app, id, layer, (x, y, w, h))."""
    out = []
    for w in CG.CGWindowListCopyWindowInfo(CG.kCGWindowListOptionOnScreenOnly | CG.kCGWindowListExcludeDesktopElements,
                                           CG.kCGNullWindowID) or ():
        b = w["kCGWindowBounds"]
        out.append((int(w["kCGWindowOwnerPID"]), str(w.get("kCGWindowOwnerName", "")), int(w["kCGWindowNumber"]),
                    int(w["kCGWindowLayer"]), (b["X"], b["Y"], b["Width"], b["Height"])))
    return out


def _find(windows):
    """Where Roblox is in that list, or None. Its biggest window is the game."""
    mine = [i for i, w in enumerate(windows) if w[1] in APPS and w[3] == 0 and w[0] != os.getpid()]
    return max(mine, key=lambda i: windows[i][4][2] * windows[i][4][3], default=None)


def playing():
    with objc.autorelease_pool():
        return _find(_windows()) is not None


def _pixels(x, y):
    """How many real pixels there are to a point on the display showing this place."""
    found, ids, n = CG.CGGetDisplaysWithPoint((x, y), 1, None, None)
    mode = CG.CGDisplayCopyDisplayMode(ids[0] if n else CG.CGMainDisplayID())
    return CG.CGDisplayModeGetPixelWidth(mode) / max(1, CG.CGDisplayModeGetWidth(mode)) if mode else 1.0


_titles = {}


def _title(wid, x, y, w):
    """How tall the game's title bar is: 28 points, or 32 for newer apps on macOS 26. Goes by whether the
    title bar's plain colour carries on past 28."""
    if wid not in _titles:
        strip = _copy(wid, (x + w * .1 + 60, y, w * .2, 40), int(w * .2), 40)
        a = np.asarray(strip).astype(int)
        _titles[wid] = 32 if abs(a[29:31] - a[20]).max() < 6 else 28
    return _titles[wid]


def roblox_box():
    """Screen box of the Roblox window while it can be seen, even if you last clicked elsewhere."""
    if problem():
        return None
    with objc.autorelease_pool():
        windows = _windows()
        i = _find(windows)
        if i is None:
            return None
        pid, _, wid, _, (x, y, w, h) = windows[i]
        if w <= 600 or h <= 300:
            return None
        # A full screen game hides the menu bar. Otherwise the window has a title bar, which isn't the game.
        if any(o[3] == CG.CGWindowLevelForKey(CG.kCGMainMenuWindowLevelKey) for o in windows):
            bar = _title(wid, x, y, w)
            y, h = y + bar, h - bar
        # the places we read from must be showing the game, not a window on top of it
        for o in windows[:i]:
            if o[0] in (pid, os.getpid()) or not 0 <= o[3] < 20:
                continue
            l, t, ow, oh = o[4]
            if any(l <= x + w * fx < l + ow and t <= y + h * fy < t + oh for fx, fy in (
                    (.53, .977), (.5, .4), (.35, .6), (.65, .6), (.05, .93), (.965, .95))):
                return None
        n = min(_pixels(x + w / 2, y + h / 2), max(1.0, 1080 / h))
        _game.update(id=wid, pid=pid, scale=n)
        return tuple(round(v * n) for v in (x, y, x + w, y + h))


def in_front():
    with objc.autorelease_pool():
        top = next((w for w in _windows() if w[3] == 0), None)
        return bool(top) and top[1] in APPS and top[0] != os.getpid()


def back_to_game():
    """Clicking the panel takes focus here, so hand it back."""
    app = _game["pid"] and NSRunningApplication.runningApplicationWithProcessIdentifier_(_game["pid"])
    if app:
        app.activateWithOptions_(2)


def scale():
    """Screen pixels for each unit Tk draws in."""
    return _game["scale"]


sharp = scale                           # our own windows are drawn just as finely


_allowed = [0.0, False]


def problem():
    """What's stopping it from working, or ""."""
    if not _allowed[1] and time.monotonic() - _allowed[0] > 2:
        _allowed[:] = time.monotonic(), bool(CG.CGPreflightScreenCaptureAccess())
    return "" if _allowed[1] else ("Allow Ticket checker in System Settings, Privacy & Security, Screen Recording. "
                                   "Then close and reopen it.")


def ask(keys):
    """Ask for any permission it needs. macOS shows each question once."""
    if not CG.CGPreflightScreenCaptureAccess():
        CG.CGRequestScreenCaptureAccess()
    if keys:
        AS.AXIsProcessTrustedWithOptions({AS.kAXTrustedCheckOptionPrompt: True})    # to click the buttons
        if not CG.CGPreflightListenEventAccess():
            CG.CGRequestListenEventAccess()                                         # to notice Q and E


# ---------- screen grabs ----------
_space = CG.CGColorSpaceCreateWithName(CG.kCGColorSpaceSRGB)


def _copy(wid, at, w, h):
    """A picture of part of one window, or of the screen if there's no window. `at` is in points, w and h in pixels."""
    with objc.autorelease_pool():
        only = CG.kCGWindowListOptionIncludingWindow if wid else CG.kCGWindowListOptionOnScreenOnly
        pic = CG.CGWindowListCreateImage(CG.CGRectMake(*at), only, wid or CG.kCGNullWindowID,
                                         CG.kCGWindowImageBoundsIgnoreFraming | CG.kCGWindowImageBestResolution)
        if pic is None:
            raise OSError("screen grab failed")
        # drawn into plain sRGB at the size asked for, whatever the display uses
        data = bytearray(w * h * 4)
        to = CG.CGBitmapContextCreate(data, w, h, 8, w * 4, _space,
                                      CG.kCGImageAlphaNoneSkipFirst | CG.kCGBitmapByteOrder32Little)
        CG.CGContextSetInterpolationQuality(to, CG.kCGInterpolationHigh)
        CG.CGContextDrawImage(to, CG.CGRectMake(0, 0, w, h), pic)
        del to
    return Image.frombytes("RGB", (w, h), bytes(data), "raw", "BGRX")


class Grabber:
    """Copies just the game's window, so nothing of ours is ever in the picture."""

    def __call__(self, box):
        x0, y0, x1, y1 = box
        w, h, n = x1 - x0, y1 - y0, _game["scale"]
        return _copy(_game["id"], (x0 / n, y0 / n, w / n, h / n), w, h)


# ---------- reading text ----------
LEVEL = Vision.VNRequestTextRecognitionLevelAccurate
FINEST = 2                                          # enlarging more only makes it slower


def can_read():
    return True


def read_lines(g):
    """Text in a greyscale picture: a list of lines, each a list of words (text, left, top, right, bottom)."""
    W, H = g.size
    with objc.autorelease_pool():
        raw = g.tobytes()
        pic = CG.CGImageCreate(W, H, 8, 8, W, CG.CGColorSpaceCreateDeviceGray(), CG.kCGImageAlphaNone,
                               CG.CGDataProviderCreateWithCFData(NSData.dataWithBytes_length_(raw, len(raw))),
                               None, False, CG.kCGRenderingIntentDefault)
        ask_ = Vision.VNRecognizeTextRequest.alloc().init()
        ask_.setRecognitionLevel_(LEVEL)
        ask_.setUsesLanguageCorrection_(False)              # station names aren't in its dictionary
        ask_.setRecognitionLanguages_(["en-US"])
        done, why = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(pic, None).performRequests_error_([ask_], None)
        if not done:
            raise OSError(f"couldn't read the text: {why}")
        out = []
        for seen in ask_.results() or ():
            best = seen.topCandidates_(1)
            if not best:
                continue
            text, words = str(best[0].string()), []
            for m in re.finditer(r"\S+", text):
                part, _ = best[0].boundingBoxForRange_error_((m.start(), len(m[0])), None)
                b = (part or seen).boundingBox()            # 0 to 1, from the bottom left
                words.append((m[0].replace("Retum", "Return"), b.origin.x * W, (1 - b.origin.y - b.size.height) * H,
                              (b.origin.x + b.size.width) * W, (1 - b.origin.y) * H))
            if words:
                out.append(words)
        return out


# ---------- sound ----------
_sounds, _sound_lock = {}, threading.Lock()


def play(path, loop=False):
    with _sound_lock, objc.autorelease_pool():
        s = _sounds.get(path) or NSSound.alloc().initWithContentsOfFile_byReference_(str(path), True)
        if s:
            _sounds[path] = s
            s.stop()
            s.setLoops_(loop)
            s.play()


_tune = []


def tune(path=None, aloud=True):
    """Play a .wav or .mp3 once, or stop it if there's no path. True if it can be played. aloud=False only finds that out."""
    with _sound_lock, objc.autorelease_pool():
        while _tune:
            _tune.pop().stop()
        s = NSSound.alloc().initWithContentsOfFile_byReference_(str(path), False) if path else None
        if s:
            _tune.append(s)
        return bool(s) and (not aloud or bool(s.play()))


def hush():
    with _sound_lock:
        for s in _sounds.values():
            s.stop()


# ---------- our windows ----------
_count = itertools.count(1)
_floats = []
CLEAR = "systemTransparent"


def clear(colour):
    """The background Tk should use for see-through."""
    return CLEAR


def _native(w):
    """The macOS window behind a Tk one. Tk doesn't say which it is, so go by a title nothing else has."""
    w.update_idletasks()
    return next((n for n in NSApp().windows() if n.title() == w.title()), None)


def float_window(w, through=False, clear=None, alpha=1.0, hidden=False):
    """Make a Tk window float over the game. Returns what place() needs.
    through: clicks go to the game. clear: see-through background. hidden: left out of screen grabs."""
    NSApp().setActivationPolicy_(1)                         # no Dock icon, and allowed over full screen games
    w.title(f"Ticket checker {next(_count)}")
    w.attributes("-topmost", True)
    w.attributes("-alpha", alpha)
    if clear:
        w.attributes("-transparent", True)
    n = _native(w)
    if n is not None:
        n.setHasShadow_(False)
        n.setHidesOnDeactivate_(False)
        # on every desktop, over full screen apps, and left alone by Mission Control
        n.setCollectionBehavior_(1 << 0 | 1 << 4 | 1 << 6 | 1 << 8)
        if hidden:
            n.setSharingType_(0)
        n.setLevel_(1000)                                   # above full screen games
        _floats.append((w, n))
    place((w, n, through), -9000, -9000, 10, 10)
    return w, n, through


def keep_on_top():
    """Put our floating windows back above anything that has got over them, in the same order and without taking focus."""
    _floats[:] = [(w, n) for w, n in _floats if w.winfo_exists()]
    with objc.autorelease_pool():
        mine, others, covered = {int(n.windowNumber()): n for _, n in _floats}, [], False
        ours = []
        for pid, _, wid, layer, (x, y, w, h) in _windows():     # front to back
            if wid in mine:
                ours.append(mine[wid])
                covered = covered or layer != 1000 or any(x < l + ow and l < x + w and y < t + oh and t < y + h for l, t, ow, oh in others)
            elif pid != os.getpid() and layer <= 1000:          # higher ones, like the mouse, belong there
                others.append((x, y, w, h))
        if covered:
            for n in reversed(ours):
                n.setLevel_(1000)
                n.orderFrontRegardless()


def place(h, x, y, w, ht):
    win, n, through = h
    win.geometry(f"{int(w)}x{int(ht)}+{int(x)}+{int(y)}")
    if n is not None:                                       # Tk can put these back when it moves a window
        if n.level() != 1000:
            n.setLevel_(1000)
        if n.ignoresMouseEvents() != through:
            n.setIgnoresMouseEvents_(through)


def show(face, h, pic, clear):
    """Put the panel's picture in its window, with the clear colour made see-through.
    Tk won't draw pictures in a see-through window here, so macOS does it. Clicks still reach Tk."""
    n = h[1]
    if n is None:
        return
    a = np.array(pic.convert("RGBA"))
    a[(a[..., :3] == clear).all(-1)] = 0
    out = io.BytesIO()
    Image.fromarray(a).save(out, "PNG", compress_level=1)
    with objc.autorelease_pool():
        image = NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(out.getvalue(), len(out.getvalue())))
        if not hasattr(face, "view"):
            face.view = NSImageView.alloc().initWithFrame_(n.contentView().bounds())
            face.view.setImageScaling_(1)                   # fit the window, so it's sharp on a Retina screen
            face.view.setAutoresizingMask_(2 | 16)
            n.contentView().addSubview_(face.view)
        face.view.setImage_(image)


def dark_bar(w):
    n = _native(w)
    if n is not None:
        n.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameDarkAqua"))
    NSApp().activateIgnoringOtherApps_(True)


# ---------- mouse and keyboard ----------
def cursor():
    """In points, like everything Tk draws."""
    p = CG.CGEventGetLocation(CG.CGEventCreate(None))
    return int(p.x), int(p.y)


def held(key):
    if key < 0:
        return bool(CG.CGEventSourceButtonState(_session, -key - 1))
    return bool(CG.CGEventSourceKeyState(_session, key))


class Mouse:
    """In screen pixels, like the pictures the buttons are found in."""

    @staticmethod
    def _send(kind, x, y):
        CG.CGEventPost(CG.kCGHIDEventTap, CG.CGEventCreateMouseEvent(None, kind, (x, y), CG.kCGMouseButtonLeft))

    def pos(self):
        x, y = cursor()
        return x * _game["scale"], y * _game["scale"]

    def move(self, x, y):
        x, y = x / _game["scale"], y / _game["scale"]
        self._send(CG.kCGEventMouseMoved, x + 1, y)         # a nudge, so the game sees it arrive
        self._send(CG.kCGEventMouseMoved, x, y)

    def button(self, down):
        p = CG.CGEventGetLocation(CG.CGEventCreate(None))
        self._send(CG.kCGEventLeftMouseDown if down else CG.kCGEventLeftMouseUp, p.x, p.y)


# ---------- odds and ends ----------
def hurry():
    """macOS already puts an app you're using first."""


def open_file(path):
    subprocess.Popen(["open", str(path)])


def message(text):
    subprocess.run(["osascript", "-e", 'on run a\ndisplay dialog (item 1 of a) with title "Ticket checker" buttons {"OK"} '
                    'default button 1\nend run', text], capture_output=True)


_lock = []


def alone(wait):
    """False if the checker is already open."""
    f = open(DATA / "open.lock", "w")
    end = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _lock.append(f)                                 # kept until this program ends
            return True
        except OSError:
            if time.monotonic() > end:
                return False
            time.sleep(.3)


F = "/System/Library/Fonts/HelveticaNeue.ttc"
FACES = {"bold": (F, 1), "semi": (F, 10), "text": (F, 0)}   # no icon font here: icons.py draws them


def ui(face, size):
    """A font for Tk. macOS draws the same number about a quarter smaller. Below zero it's in pixels already."""
    size = round(size * 1.3) if size > 0 else size
    return ("Helvetica Neue", size) if face == "text" else ("Helvetica Neue", size, "bold")


def _load(code):
    """macOS functions are only looked up when first used, and two threads doing that at once can crash.
    So look up every one named in this file now, while there's only one thread."""
    for name in code.co_names:
        for lib in (CG, AS, Vision):
            getattr(lib, name, None)
    for part in code.co_consts:
        if hasattr(part, "co_names"):
            _load(part)


for _thing in list(globals().values()):
    for _part in [_thing] + (list(vars(_thing).values()) if isinstance(_thing, type) else []):
        _part = getattr(_part, "__func__", _part)
        if getattr(_part, "__module__", "") == __name__ and hasattr(_part, "__code__"):
            _load(_part.__code__)

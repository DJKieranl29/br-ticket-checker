"""Everything that talks to Windows itself."""
import asyncio
import ctypes
import os
import threading
import time
import winsound
from ctypes import wintypes

from PIL import Image, ImageTk
from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter

u = ctypes.windll.user32
ctypes.windll.shcore.SetProcessDpiAwareness(2)
u.FindWindowW.restype = u.GetForegroundWindow.restype = u.GetParent.restype = wintypes.HWND
u.WindowFromPoint.restype, u.WindowFromPoint.argtypes = wintypes.HWND, [wintypes.POINT]
u.GetAncestor.restype, u.GetAncestor.argtypes = wintypes.HWND, [wintypes.HWND, wintypes.UINT]
u.GetTopWindow.restype = u.GetWindow.restype = wintypes.HWND
u.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
u.IsWindowVisible.argtypes = [wintypes.HWND]
u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
u.IsIconic.argtypes = [wintypes.HWND]
u.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
u.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]

Q, E = 0x51, 0x45
HELD = (0x01, 0x02, 0x11, 0x12, 0x5B, 0x5C)         # mouse buttons, Ctrl, Alt, Windows
_ours = set()                                       # our own windows that may sit over the game
_floats, _above = set(), set()                      # all that float, and windows Windows itself keeps above them


# ---------- the game's window ----------
# The rest of the program works in screen pixels, except that a very small or very big game is treated as if it was
# 1080 of them tall: that's what the text reader is best at. Places and pictures are turned back and forth here.
_zoom = [1.0]


def zoom(H):
    return 1.0 if 880 <= H <= 1700 or H < 300 else 1080 / H


def playing():
    """Roblox's window, if it's open at all."""
    return u.FindWindowW("WINDOWSCLIENT", "Roblox") or u.FindWindowW(None, "Roblox")


def roblox_box():
    """Screen box of the Roblox window while it can be seen, even if you last clicked elsewhere."""
    h = playing()
    if not h or u.IsIconic(h):
        return None
    r, p = wintypes.RECT(), wintypes.POINT(0, 0)
    u.GetClientRect(h, ctypes.byref(r))
    u.ClientToScreen(h, ctypes.byref(p))
    if r.right <= 600:
        return None
    if u.GetForegroundWindow() != h:
        # the places we read from must be showing the game, not a window on top of it
        for fx, fy in ((.53, .977), (.5, .4), (.35, .6), (.65, .6), (.05, .93), (.965, .95)):
            at = wintypes.POINT(p.x + int(r.right * fx), p.y + int(r.bottom * fy))
            if u.GetAncestor(u.WindowFromPoint(at), 2) not in _ours | {h}:
                return None
    _zoom[0] = n = zoom(r.bottom)
    return tuple(round(v * n) for v in (p.x, p.y, p.x + r.right, p.y + r.bottom))


def in_front():
    h = u.FindWindowW("WINDOWSCLIENT", "Roblox")
    return bool(h) and u.GetForegroundWindow() == h


def back_to_game():
    """Our windows never take focus here, so there's nothing to give back."""


def scale():
    """The program's pixels for each unit Tk draws in."""
    return _zoom[0]


def sharp():
    """Real pixels for each unit Tk draws in: how finely to draw our own windows."""
    return 1


def problem():
    """What's stopping it from working, or ""."""
    return ""


def ask(keys):
    """Ask for any permission it needs."""


# ---------- screen grabs ----------
_u, _g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
_P = ctypes.c_void_p
for f, res, args in (
        (_u.GetDC, _P, [_P]), (_g.CreateCompatibleDC, _P, [_P]), (_g.SelectObject, _P, [_P, _P]),
        (_g.DeleteObject, wintypes.BOOL, [_P]),
        (_g.CreateDIBSection, _P, [_P, _P, wintypes.UINT, ctypes.POINTER(_P), _P, wintypes.DWORD]),
        (_g.BitBlt, wintypes.BOOL, [_P] + [ctypes.c_int] * 4 + [_P, ctypes.c_int, ctypes.c_int, wintypes.DWORD])):
    f.restype, f.argtypes = res, args


class _Header(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("planes", wintypes.WORD),
                ("bits", wintypes.WORD), ("comp", wintypes.DWORD), ("img", wintypes.DWORD), ("xp", wintypes.LONG),
                ("yp", wintypes.LONG), ("used", wintypes.DWORD), ("imp", wintypes.DWORD)]


class Grabber:
    """Keeps its buffers between calls. Use each one from a single thread."""

    def __init__(self):
        self.screen, self.mem, self.cache = _u.GetDC(None), None, {}

    def __call__(self, box):
        n = _zoom[0]
        if n == 1:
            return self._grab(box)
        size = max(1, box[2] - box[0]), max(1, box[3] - box[1])
        l, t = round(box[0] / n), round(box[1] / n)
        return self._grab((l, t, l + max(1, round(size[0] / n)), t + max(1, round(size[1] / n)))).resize(size, Image.LANCZOS)

    def _grab(self, box):
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        if (w, h) not in self.cache:
            if len(self.cache) > 6:                 # the window was resized a lot
                for _, bmp, _ in self.cache.values():
                    _g.DeleteObject(bmp)
                self.cache.clear()
            head = _Header(ctypes.sizeof(_Header), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            bits, dc = _P(), _g.CreateCompatibleDC(self.screen)
            bmp = _g.CreateDIBSection(self.screen, ctypes.byref(head), 0, ctypes.byref(bits), None, 0)
            _g.SelectObject(dc, bmp)
            self.cache[w, h] = (dc, bmp, bits)
        dc, _, bits = self.cache[w, h]
        if not _g.BitBlt(dc, 0, 0, w, h, self.screen, x0, y0, 0x00CC0020):
            raise OSError("screen grab failed")
        return Image.frombytes("RGB", (w, h), ctypes.string_at(bits, w * h * 4), "raw", "BGRX")


# ---------- reading text ----------
_local = threading.local()          # the Windows reader does one job at a time, so one per thread


FINEST = 9                          # the most a picture is enlarged before reading


def can_read():
    return OcrEngine.try_create_from_user_profile_languages() is not None


def read_lines(g):
    """Text in a greyscale picture: a list of lines, each a list of words (text, left, top, right, bottom)."""
    if not hasattr(_local, "engine"):
        _local.engine = OcrEngine.try_create_from_user_profile_languages()
        _local.loop = asyncio.new_event_loop()
    w = DataWriter()
    w.write_bytes(g.tobytes())
    bmp = SoftwareBitmap.create_copy_from_buffer(w.detach_buffer(), BitmapPixelFormat.GRAY8, g.width, g.height)

    async def go():
        return await _local.engine.recognize_async(bmp)

    box = lambda word: (lambda r: (word.text, r.x, r.y, r.x + r.width, r.y + r.height))(word.bounding_rect)
    return [[box(word) for word in line.words] for line in _local.loop.run_until_complete(go()).lines]


# ---------- sound ----------
def play(path, loop=False):
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                       | (winsound.SND_LOOP if loop else 0))


def tune(path=None, aloud=True):
    """Play a .wav or .mp3 once, or stop it if there's no path. True if it can be played. aloud=False only finds that out. Always call it from one thread."""
    say = lambda what: ctypes.windll.winmm.mciSendStringW(what, None, 0, None)
    say("close brtune")
    return bool(path) and not say(f'open "{path}" type mpegvideo alias brtune') and (not aloud or not say("play brtune"))


def hush():
    winsound.PlaySound(None, winsound.SND_PURGE)


# ---------- our windows ----------
def clear(colour):
    """The background Tk should use for see-through."""
    return colour


def float_window(w, through=False, clear=None, alpha=1.0, hidden=False):
    """Make a Tk window float over the game without taking focus. Returns what place() needs.
    through: clicks go to the game. clear: the colour to see through. hidden: left out of screen grabs."""
    w.attributes("-topmost", True, "-alpha", alpha)
    if clear:
        w.attributes("-transparentcolor", clear)
    w.update_idletasks()
    h = u.GetParent(w.winfo_id()) or w.winfo_id()
    # never takes focus, not in alt-tab
    u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x08000000 | 0x80 | (0x80020 if through else 0))
    if hidden:
        u.SetWindowDisplayAffinity(h, 0x11)
        _ours.add(h)
    _floats.add(h)
    return h


def _covering():
    """(our floating windows from the top down, the ones of other programs that cover any of them)."""
    ours, others, over, h = [], [], set(), u.GetTopWindow(None)
    pid, me = wintypes.DWORD(), os.getpid()
    for _ in range(3000):                               # they can change places meanwhile, so never for ever
        if not h or len(ours) == len(_floats):
            break
        if u.IsWindowVisible(h):
            r = wintypes.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            if h in _floats:
                ours.append(h)
                if r.right > -8000:                     # not one that's been put away
                    over |= {o for o, b in others if b.left < r.right and r.left < b.right and b.top < r.bottom and r.top < b.bottom}
            elif r.right > r.left and r.bottom > r.top:
                u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if pid.value != me:
                    others.append((h, r))
        elif h in _floats:
            ours.append(h)
        h = u.GetWindow(h, 2)
    return ours, over


def keep_on_top():
    """Put our floating windows back above anything that has got over them, in the same order and without taking focus."""
    global _above
    ours, over = _covering()
    _floats.intersection_update(ours)                   # the rest have closed
    _ours.intersection_update(ours)
    if not over - _above:
        _above &= over
        return
    for h in reversed(ours):
        u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0200)
    _above = _covering()[1]                             # the Start menu and the like: nothing can go over those


def place(h, x, y, w, ht):
    """Straight through Windows: Tk resizes these but doesn't reliably move them."""
    u.SetWindowPos(h, -1, x, y, w, ht, 0x0010 | 0x0200)     # topmost, without taking focus


def show(face, h, pic, clear):
    """Put the panel's picture in its window."""
    face.pic = ImageTk.PhotoImage(pic)                  # keep it, or Tk shows nothing
    face.config(image=face.pic)


def dark_bar(w):
    dark, bar = ctypes.c_int(1), u.GetAncestor(ctypes.c_void_p(w.winfo_id()), 2)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(bar), 20, ctypes.byref(dark), 4)


# ---------- mouse and keyboard ----------
def cursor():
    p = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def held(key):
    return bool(u.GetAsyncKeyState(key) & 0x8000)


class Mouse:
    """In the program's pixels, like the pictures the buttons are found in."""

    def pos(self):
        x, y = cursor()
        return x * _zoom[0], y * _zoom[0]

    def move(self, x, y):
        u.SetCursorPos(round(x / _zoom[0]), round(y / _zoom[0]))
        u.mouse_event(1, 1, 0, 0, 0)                # a nudge each way, so the game sees it arrive
        u.mouse_event(1, -1, 0, 0, 0)

    def button(self, down):
        u.mouse_event(2 if down else 4, 0, 0, 0, 0)


# ---------- odds and ends ----------
def hurry():
    """Short bursts of work: don't queue behind everything else on a busy PC."""
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x8000)       # above normal


def open_file(path):
    os.startfile(path)


def message(text):
    u.MessageBoxW(None, text, "Ticket checker", 0x40)


def alone(wait):
    """False if the checker is already open. After an update the last one may still be closing."""
    k = ctypes.windll.kernel32
    end = time.monotonic() + wait
    while True:
        h = k.CreateMutexW(None, False, "BRTicketChecker")
        if k.GetLastError() != 183:
            return True                                 # kept until this program ends
        k.CloseHandle(ctypes.c_void_p(h))
        if time.monotonic() > end:
            return False
        time.sleep(.3)


F = "C:/Windows/Fonts/"
FACES = {"bold": (F + "segoeuib.ttf", 0), "semi": (F + "seguisb.ttf", 0), "text": (F + "segoeui.ttf", 0), "icon": (F + "segmdl2.ttf", 0)}
_UI = {"text": "Segoe UI", "semi": "Segoe UI Semibold", "black": "Segoe UI Black"}


def ui(face, size):
    """A font for Tk."""
    return _UI[face], size

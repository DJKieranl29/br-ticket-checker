"""Q and E for the two ticket buttons. One press by you is one click on a button that's showing.

It never decides anything: it only looks at which buttons are there when you press a key.
"""
import ctypes
import threading
import time
import traceback
from ctypes import wintypes

from PIL import Image

import checker as c

Q, E = 0x51, 0x45
HELD = (0x01, 0x02, 0x11, 0x12, 0x5B, 0x5C)         # mouse buttons, Ctrl, Alt, Windows
u = ctypes.windll.user32


def target(labels, key, guarding=False, invalid=False):
    """The label a key stands for, from [(text, box)], or None. E: accept, reject or kick. Q: cancel.
    While guarding only cancel works. E never accepts a ticket the checker says is invalid."""
    if guarding:
        words = () if key == E else ("cancel",)
    else:
        words = (("reject", "kick") if invalid else ("accept", "reject", "kick")) if key == E else ("cancel",)
    for word in words:
        for text, box in labels:
            if word in c.look(text) or c.look(word) in c.look(text):
                return text, box
    return None


def where(W, H):
    """The strip holding the buttons."""
    k = H / 1080
    return int(W / 2 - 210 * k), int(H - 47 * k), int(W / 2 + 210 * k), int(H - 2 * k)


def button_box(pic):
    """Box of the Accept, Reject or Kick button inside a picture of the strip, or None."""
    labels = [(l[2], l[3]) for scale in (2, 3) for l in c.ocr(pic, scale=scale)]
    act, k = target(labels, E), pic.height / 45
    stay = target(labels, Q, True)
    if not act:
        return None
    left = act[1][0] - 34 * k
    if stay:
        left = max(left, stay[1][2] + 17 * k)           # never over Cancel
    return int(left), int(2 * k), int(act[1][2] + 18 * k), pic.height


def hint(verdict, none, rejecting):
    """Reminder of what the keys do on this ticket."""
    if none:
        return "E kicks them off, Q cancels"
    if rejecting:
        return "E rejects, Q cancels"
    if verdict == c.INVALID:                            # E would accept it at this point
        return "Click what's wrong, then E rejects. Q cancels"
    return "E accepts, Q cancels"


class Mouse:
    def pos(self):
        p = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    def move(self, x, y):
        u.SetCursorPos(x, y)
        u.mouse_event(1, 1, 0, 0, 0)                # a nudge each way, so the game sees it arrive
        u.mouse_event(1, -1, 0, 0, 0)

    def button(self, down):
        u.mouse_event(2 if down else 4, 0, 0, 0, 0)


class Keys(threading.Thread):
    def __init__(self, stop, grabber, game_box, in_front, on, note, mouse=None, held=None, guarding=lambda: False,
                 invalid=lambda: False, refused=lambda: None):
        super().__init__(daemon=True)
        self.stop, self.grabber, self.game_box, self.in_front, self.on, self.note = stop, grabber, game_box, in_front, on, note
        self.mouse = mouse or Mouse()
        self.held = held or (lambda k: bool(u.GetAsyncKeyState(k) & 0x8000))
        self.last, self.guarding = 0.0, guarding
        self.invalid, self.refused = invalid, refused       # refused: told when E would have accepted an invalid ticket

    def press(self, grab, key):
        """Click the button this key stands for. Returns its label, or None if there wasn't one."""
        box = self.game_box()
        if not box:
            return None
        W, H = box[2] - box[0], box[3] - box[1]
        look = lambda b: grab((box[0] + b[0], box[1] + b[1], box[0] + b[2], box[1] + b[3]))
        if not c.is_prompt(look(c.prompt_box(W, H))):
            return None
        at = where(W, H)
        pic = look(at)
        hit, bad = None, self.invalid()
        for scale in (2, 3):
            hit = hit or target([(l[2], l[3]) for l in c.ocr(pic, scale=scale)], key, self.guarding(), bad)
        if not hit and bad and key == E and not self.guarding():
            self.refused()
        if not hit or not self.in_front():
            return None
        text, (l, t, r, b) = hit
        back = self.mouse.pos()
        self.mouse.move(int(box[0] + at[0] + (l + r) / 2), int(box[1] + at[1] + (t + b) / 2))
        time.sleep(.04)
        self.mouse.button(True)
        try:
            time.sleep(.04)
        finally:
            self.mouse.button(False)
        time.sleep(.04)
        self.mouse.move(*back)
        return text

    def run(self):
        grab, was, live = self.grabber(), {Q: True, E: True}, False
        c.ocr(Image.new("L", (420, 45), 40), scale=2)      # load the reader now, not on the first press
        while not self.stop.is_set():
            try:
                live = self.on() and self.in_front()
                for key in (Q, E):
                    down = self.held(key) if live else True     # a key already down when we start doesn't count
                    if down and not was[key] and live and not any(self.held(h) for h in HELD) \
                            and time.perf_counter() - self.last > .4:
                        if self.press(grab, key):
                            self.last = time.perf_counter()
                    was[key] = down
            except Exception:
                self.note(traceback.format_exc())
                time.sleep(1)
            time.sleep(.01 if live else .1)

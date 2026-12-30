"""Q and E for the two ticket buttons. One press by you is one click on a button that's showing.

It never decides anything: it only looks at which buttons are there when you press a key.
"""
import threading
import time
import traceback

import numpy as np
from PIL import Image

import checker as c
import lens
from system import E, HELD, Q, Mouse, held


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


def search(grab, box):
    """The buttons, wherever they are along the bottom and whatever size: [(text, box in the window)].
    Only when Cancel is showing with a green or red button beside it, so words in the game are never clicked."""
    W, H = box[2] - box[0], box[3] - box[1]
    k = H / 1080
    x, y, r = max(0, int(W / 2 - 330 * k)), int(H - 110 * k), min(W, int(W / 2 + 330 * k))
    pic = grab((box[0] + x, box[1] + y, box[0] + r, box[3]))
    for scale in (2, 3):
        labels = [(l[2], l[3]) for l in c.ocr(pic, scale=scale)]
        stay = next((l for l in labels if c.look("cancel") in c.look(l[0]) and len(c.look(l[0])) < 9), None)
        if not stay:
            continue
        _, (_, t, right, b) = stay
        tall = b - t
        beside = [l for l in labels if l[1][0] > right and abs(l[1][1] + l[1][3] - t - b) < tall]
        act = target(beside, E)
        if not act:
            continue
        al, at, ar, ab = act[1]
        a = np.asarray(pic.crop((al, max(0, at - tall // 3), ar, min(pic.height, ab + tall // 3))).convert("RGB")).astype(int)
        red, green, blue = a[..., 0], a[..., 1], a[..., 2]
        if max(((green > 120) & (green - red > 45) & (green - blue > 45)).mean(),
               ((red > 120) & (red - green > 45) & (red - blue > 35)).mean()) > .3:
            return [(s, (l + x, t + y, r_ + x, b + y)) for s, (l, t, r_, b) in (stay, act)]
    return []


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
        return "Click what's wrong, then E. Q cancels"
    return "E accepts, Q cancels"


class Keys(threading.Thread):
    def __init__(self, stop, grabber, game_box, in_front, on, note, mouse=None, down=None, guarding=lambda: False,
                 invalid=lambda: False, refused=lambda: None):
        super().__init__(daemon=True)
        self.stop, self.grabber, self.game_box, self.in_front, self.on, self.note = stop, grabber, game_box, in_front, on, note
        self.mouse = mouse or Mouse()
        self.held = down or held
        self.last, self.guarding = 0.0, guarding
        self.invalid, self.refused = invalid, refused       # refused: told when E would have accepted an invalid ticket

    def press(self, grab, key):
        """Click the button this key stands for. Returns its label, or None if there wasn't one."""
        box = self.game_box()
        if not box:
            return None
        W, H = box[2] - box[0], box[3] - box[1]
        look = lambda b: lens.see(grab, box, "buttons", b)
        hit, bad = None, self.invalid()
        prompt = c.is_prompt(look(c.prompt_box(W, H)))
        if prompt:
            at = where(W, H)
            pic = look(at)
            for scale in (2, 3):
                hit = hit or target([(l[2], l[3]) for l in c.ocr(pic, scale=scale)], key, self.guarding(), bad)
            if hit:
                l, t, r, b = hit[1]
                hit = hit[0], lens.back("buttons", W, H, (at[0] + l, at[1] + t, at[0] + r, at[1] + b))
        shown = [] if hit else search(grab, box)
        hit = hit or target(shown, key, self.guarding(), bad)
        if not hit and (prompt or shown) and bad and key == E and not self.guarding():
            self.refused()
        if not hit or not self.in_front():
            return None
        text, (l, t, r, b) = hit
        back = self.mouse.pos()
        self.mouse.move(int(box[0] + (l + r) / 2), int(box[1] + (t + b) / 2))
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

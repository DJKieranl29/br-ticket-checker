"""Tests for Q and E. Pretends to be the mouse and keyboard, so nothing really gets clicked."""
import sys
import threading
import time

from PIL import Image

import checker as c
import keys as K

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


A = [("X Cancel", 1), ("Accept Ticket", 2)]
R = [("X Cancel", 1), ("! Reject Ticket", 3)]
P = [("X Cancel", 1), ("! Kick Passenger off Train", 4)]
for name, labels, e, q in (("accept", A, 2, 1), ("reject", R, 3, 1), ("kick", P, 4, 1), ("none", [], None, None)):
    got = [(K.target(labels, k) or (0, None))[1] for k in (K.E, K.Q)]
    ok(f"{name} screen: E and Q", got == [e, q], got)

for name, labels, q in (("accept", A, 1), ("reject", R, 1), ("kick", P, 1)):
    got = [(K.target(labels, k, True) or (0, None))[1] for k in (K.E, K.Q)]
    ok(f"guarding, {name} screen: only cancel", got == [None, q], got)

for name, labels, e in (("accept", A, None), ("reject", R, 3), ("kick", P, 4)):
    got = [(K.target(labels, k, False, True) or (0, None))[1] for k in (K.E, K.Q)]
    ok(f"invalid, {name} screen: E never accepts", got == [e, 1], got)

ok("invalid, nothing picked: never says E accepts", "accept" not in K.hint(c.INVALID, False, False) and "Click" in K.hint(c.INVALID, False, False))
ok("other reminders", [K.hint(c.VALID, False, False)[:9], K.hint(c.INVALID, False, True)[:9], K.hint(c.INVALID, True, True)[:7]] == ["E accepts", "E rejects", "E kicks"])


class Mouse:
    def __init__(self):
        self.did, self.at = [], (500, 500)

    def pos(self):
        return self.at

    def move(self, x, y):
        self.at = x, y
        self.did.append((x, y))

    def button(self, down):
        self.did.append("down" if down else "up")


for path, e, q in [a.split("=") for a in sys.argv[1:] if a.count("=") == 2]:     # picture=E's x=Q's x
    im, now, front, on, inv, no = Image.open(path).convert("RGB"), set(), [True], [True], [False], []
    stop, m = threading.Event(), Mouse()
    t = K.Keys(stop, lambda: im.crop, lambda: (0, 0, 1920, 1080), lambda: front[0], lambda: on[0], print, m, lambda k: k in now,
               invalid=lambda: inv[0], refused=lambda: no.append(1))
    t.start()
    time.sleep(1)

    def tap(*ks, hold=.7):
        m.did.clear()
        now.update(ks); time.sleep(hold); now.clear(); time.sleep(.15)
        return list(m.did)

    for key, x in ((K.E, e), (K.Q, q)):
        d = tap(key)
        good = d == [] if x == "-" else len(d) == 4 and abs(d[0][0] - int(x)) < 25 and 1040 < d[0][1] < 1072 \
            and d[1:] == ["down", "up", (500, 500)]
        ok(f"{path[-14:]} {chr(key)}: one click, mouse put back", good, d)
    ok("  Ctrl held: ignored", tap(0x11, K.E, hold=.2) == [])
    ok("  dragging a card: ignored", tap(0x01, K.Q, hold=.2) == [])
    inv[0] = True
    d, accept = tap(K.E), c.is_prompt(im.crop(c.prompt_box(*im.size))) and not c.is_rejecting(im.crop(c.prompt_box(*im.size)))
    ok("  invalid: E held back only on Accept", (d == [] and len(no) == 1) if accept else (bool(d) == (e != "-") and (e == "-" or not no)), d, no)
    inv[0] = False
    front[0] = False
    ok("  another window in front: ignored", tap(K.E, hold=.2) == [])
    front[0], on[0] = True, False
    ok("  turned off: ignored", tap(K.E, hold=.2) == [])
    stop.set()
print("failed:", bad)

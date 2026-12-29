"""Reads a pretend game screen from start to finish. Run: python test_game.py"""
import sys
import time

import checker as c
import keys as K
import trip
from pretend import STOPS, screen

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


sched = c.Schedule()
sched.update(screen())
ok("timetable", [c.look(n) for n in sched.ordered()] == [c.look(n) for n, _ in STOPS], sched.ordered())
ok("timetable: whole and at the first stop", sched.complete and sched.current == 379, sched.complete, sched.current)
rules = c.read_rules(screen())
ok("valid types", [c.norm(a) for a in rules.allowed] == ["anytime", "offpeak"] and not rules.first_area, rules)
ok("valid dates", str(rules.today) == "2026-12-29" and str(rules.returns_until) == "2027-01-27", rules)
for name, want, part, options in (
        ("good", c.VALID, "", dict(dest=("BGN", "BELMOND GREEN"))),
        ("station not served", c.INVALID, "To", {}),
        ("wrong day", c.INVALID, "Date", dict(dest=("LTN", "LEATON"), day="02 Jan 2027")),
        ("return still valid", c.VALID, "", dict(dest=("LTN", "LEATON"), day="02 Jan 2027", label="VALID UNTIL")),
        ("wrong type", c.INVALID, "Type", dict(dest=("LTN", "LEATON"), kind="Super Off-Peak Single"))):
    im = screen(**options)
    boxes = c.find_cards(im)
    start = time.perf_counter()
    t, r, sure = c.read_quick(im, boxes, {})
    how = "quick"
    if not sure:
        t, how = c.read_ticket(im, boxes), "careful"
    took = (time.perf_counter() - start) * 1000
    got = c.check(t, r, sched) if t else (None, [])
    ok(f"ticket: {name} ({how}, {took:.0f} ms)", got[0] == want and [f for f, _ in got[1]] == ([part] if part else []), got, t, boxes)
for rejecting in (False, True):
    im = screen(rejecting=rejecting)
    at = K.where(*im.size)
    labels = [(l[2], l[3]) for l in c.ocr(im.crop(at), scale=2)]
    e, q = K.target(labels, K.E), K.target(labels, K.Q)
    ok(f"buttons, {'reject' if rejecting else 'accept'}", c.ticket_prompt(im) and e and q and abs(at[0] + (e[1][0] + e[1][2]) / 2 - 1015) < 30, labels)
pic = screen(ticket=False, message="Doors open").crop(trip.Watch.where(1920, 1080))
ok("message at the top", trip.cue(trip.Watch.read(pic)) == trip.OPEN, trip.Watch.read(pic))
ok("no ticket open", not c.ticket_prompt(screen(ticket=False)))
# a timetable drawn somewhere else, at another size
for size, x, low in ((1.3, 0, 0), (.7, 0, 0), (1.15, 60, 30)):
    from PIL import Image
    im = screen(ticket=False)
    cut = im.crop((0, 860, 215, 1080))
    im.paste((24, 27, 32), (0, 860, 215, 1080))
    cut = cut.resize((round(cut.width * size), round(cut.height * size)), Image.LANCZOS)
    im.paste(cut, (x, 1080 - low - cut.height))
    lost, at = c.Schedule(), c.find_schedule(im)
    lost.update(im)
    s = c.Schedule()
    good = at and s.update(im, c.table_area(1920, 1080, c.table_place(1080, at)))
    ok(f"finds a timetable {size} times the size", good and s.complete and len(s.rows) == 5 and not lost.complete, at, s.seen, lost.seen)
ok("no timetable to find", c.find_schedule(im.crop((960, 0, 1920, 1080))) is None)
from panel import corrected
c.Schedule.fix = corrected({}, {"Leaton"}, "Seaton Bay")
s = c.Schedule()
s.update(screen(ticket=False))
c.Schedule.fix = {}
ok("a corrected station name is used", "Seaton Bay" in s.ordered() and len(s.rows) == 5, s.ordered())
print("failed:", bad)
sys.exit(bad)

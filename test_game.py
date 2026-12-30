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
for left in range(1, len(STOPS)):
    s, want = c.Schedule(), int(STOPS[left][1][:2]) * 60 + int(STOPS[left][1][3:])
    s.update(screen(left=left))
    once = s.settled
    s.update(screen(left=left))
    ok(f"{left} crossed out: next is {STOPS[left][0]}, after a second look", not once and s.settled and s.current == want, s.current, want)
rules = c.read_rules(screen())
ok("valid types", [c.norm(a) for a in rules.allowed] == ["anytime", "offpeak"] and not rules.first_area, rules)
ok("valid dates", str(rules.today) == "2026-12-29" and str(rules.returns_until) == "2027-01-27", rules)
for size in (1.06, 1.11, 1.2):                          # some screens show the box bigger, cutting off today's date
    import lens
    im = screen(ticket=False)
    box = im.crop((1777, 923, 1920, 1080))
    box = box.resize((round(box.width * size), round(box.height * size)))
    im.paste(box, (1920 - box.width, 1080 - box.height))
    big = c.read_rules(lens.frame(im.crop, (0, 0, 1920, 1080), "types"))
    ok(f"valid types and dates {size} times the size", (big.today, big.returns_until, [c.norm(a) for a in big.allowed])
       == (rules.today, rules.returns_until, ["anytime", "offpeak"]), big)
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
full = (0, 0, 1920, 1080)
ok("no guard panel: only the usual place", trip.Watch.places(screen(ticket=False, message="Doors open").crop, full) == [trip.Watch.where(1920, 1080)])
for half, low in ((201, 198), (150, 230)):              # the guard panel at the top pushes the message down
    from PIL import ImageDraw
    im, top = screen(ticket=False), screen(ticket=False, message="Doors open").crop((860, 25, 1060, 75))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((960 - half, 67, 960 + half, low), 4, fill=(85, 85, 85))
    for x in (-half + 42, 0, half - 42):
        d.ellipse((960 + x - 26, 98, 960 + x + 26, 150), fill=(180, 30, 35))
    im.paste(top, (860, low + 8))
    said = trip.Watch.read(im.crop(trip.Watch.places(im.crop, full)[0]))
    ok(f"message under a guard panel {half * 2} wide", trip.cue(said) == trip.OPEN, said, trip.Watch.panel(im.crop, full))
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
# parts drawn at another size, put right by drawing a box round each
import debug
import lens


class Kept:
    def set(self, k, v):
        setattr(self, k, v)


def bent(size):
    """The pretend game with its ticket, types and buttons resized, and roughly drawn boxes round them."""
    flat, im = screen(), Image.new("RGB", (1920, 1080), (24, 27, 32))
    drawn = {}
    for part, (l, t, r, b), at, mark in (
            ("ticket", (1005, 540, 1323, 938), (820, 300), (10, 10, 308, 388)),
            ("types", (1775, 920, 1915, 1076), (1900 - round(140 * size), 1060 - round(156 * size)), (2, 3, 137, 153)),
            ("buttons", (770, 1010, 1150, 1078), (960 - round(190 * size), 1070 - round(68 * size)), (64, 29, 315, 63))):
        cut = flat.crop((l, t, r, b))
        im.paste(cut.resize((round(cut.width * size), round(cut.height * size)), Image.LANCZOS), at)
        drawn[part] = tuple(at[i % 2] + v * size + (3, -2, -3, 2)[i] for i, v in enumerate(mark))
    return im, drawn


for size in (1.25, .8):
    im, drawn = bent(size)
    lens.areas = {}
    before = c.is_prompt(lens.see(im.crop, (0, 0, 1920, 1080), "buttons", c.prompt_box(1920, 1080)))
    for part, rect in drawn.items():
        debug.settle(part, rect, im.crop, (0, 0, 1920, 1080), Kept())
    said = {p: debug.check(p, im.crop, (0, 0, 1920, 1080)) for p in drawn}
    ok(f"boxes drawn round things {size} times the size", all(v[1] == debug.GOOD for v in said.values()), said, lens.areas)
    img = lens.whole(im.crop, (0, 0, 1920, 1080))
    t, r, _ = c.read_quick(img, c.find_cards(img), {})
    got = c.check(t, r, sched) if t else (None, [])
    ok("  and the ticket is judged right", got[0] == c.INVALID and got[1][0][0] == "To", got, t)
    spot = lens.back("ticket", 1920, 1080, c.spots(got[1], t, c.find_cards(img), img.size)[0]) if got[1] else ()
    ok("  pointing at the right place", spot and abs(spot[0] - (820 + 162 * size)) < 14 and abs(spot[1] - (300 + 60 * size)) < 14, spot)
    hit = [b for p, *_, b in [("Q", debug.check("buttons", im.crop, (0, 0, 1920, 1080))[2][0])]][0]
    lens.areas = {}
    x0, y0, x1, y1 = drawn["ticket"]
    said = debug.settle("ticket", (x0 - 260, y0 - 90, x1 + 200, y1 + 60), im.crop, (0, 0, 1920, 1080), Kept())
    ok("  a loose box round a ticket works too", said == debug.KEPT and abs(lens.fit("ticket", 1920, 1080)[0] - size) < .03 * size, said, lens.areas)
    was = lens.areas
    said = [debug.settle(p, (300, 200, 700, 420), im.crop, (0, 0, 1920, 1080), Kept()) for p in ("ticket", "types", "buttons", "message", "timetable")]
    ok("  a box round nothing changes nothing", debug.KEPT not in said and debug.LOST in said and lens.areas == was, said, lens.areas)
    x = 960 + (867 - 960) * size
    ok("  and the buttons are where they really are", hit[0] < x < hit[2], hit, x)
lens.areas = {}
said = debug.settle("ticket", (700, 300, 1540, 1000), screen().crop, (0, 0, 1920, 1080), Kept())
ok("a loose box when it was fine already does no harm", said == debug.FINE and lens.areas == {}, said, lens.areas)
ok("a box from before that can't be right is dropped", lens.sane({"ticket": [-.07407, -.25185, .77778, .44352]}) == {})
print("failed:", bad)
sys.exit(bad)

"""Reads the pretend game on all sorts of screens. Run: python test_sizes.py [which half: 0 or 1]"""
import sys

from PIL import Image, ImageDraw

import checker as c
import keys
import lens
import overlay
import system
import trip
from pretend import STOPS, screen

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


def game(W, H, size, **options):
    """The pretend game as this window would show it: its boxes at `size`, the gaps round them and the top bar as ever."""
    src = screen(**options)
    im = Image.new("RGB", (W, H), (24, 27, 32))
    d = ImageDraw.Draw(im)
    for i in range(0, W, 160):                              # something behind it all
        d.rectangle((i, H // 4, i + 90, H // 2), fill=(34 + i % 7 * 3, 38, 46))

    def put(part, x, y):
        """x, y: which corner it stays at, each -1, 0 or 1, and where that is"""
        pic = src.crop(part)
        pic = pic.resize((round(pic.width * size), round(pic.height * size)), Image.LANCZOS)
        im.paste(pic, (round(x[1] - pic.width * (x[0] + 1) / 2), round(y[1] - pic.height * (y[0] + 1) / 2)))
    put((8, 867, 209, 1073), (-1, 8), (1, H - 7))
    put((1777, 923, 1913, 1073), (1, W - 7), (1, H - 7))
    if options.get("ticket", True):
        put((1015, 550, 1314, 929), (0, W / 2 + 20), (0, H / 2 - 30 * size))
        put((820, 1036, 1100, 1073), (0, W / 2), (1, H - 7))
    if options.get("message"):
        put((871, 28, 1049, 72), (0, W / 2), (-1, 28))
    return im


# width, height, how big the game draws things. 1 up to about 1080p and 1.5 at 1440p are from real screens
SCREENS = ((1280, 720, 1), (1366, 768, 1), (1600, 900, 1), (1920, 944, 1), (1920, 1009, 1), (1920, 1080, 1),
           (1920, 1200, 1), (2560, 1080, 1), (1680, 1050, 1), (2560, 1440, 1.5), (3440, 1440, 1.5), (2560, 1369, 1.5),
           (2560, 1600, 1.5), (3840, 2160, 2), (3840, 2160, 2.5), (5120, 1440, 1.5))
half = int(sys.argv[1]) if len(sys.argv) > 1 else None
for W, H, size in SCREENS if half is None else SCREENS[half::2]:
    whole, name = (0, 0, W, H), f"{W} x {H}, boxes at {size}"
    # on Windows a very small or very big game is read as if it was 1080 tall
    c.px = n = 1.0 if system.MAC else system.zoom(H)
    real = (W, H, size)

    def shown(**options):
        im = game(*real, **options)
        return im.resize((round(im.width * n), round(im.height * n)), Image.LANCZOS) if n != 1 else im
    im = shown(dest=("LTN", "LEATON"), kind="Super Off-Peak Single")
    W, H, size = *im.size, size * n
    whole = (0, 0, W, H)
    c.ui = 1.0
    c.ui = lens.guess(H)
    c.ui = lens.measure(im.crop, whole) or 0
    want = size * 1080 / H
    ok(f"{name}: works out the size", abs((c.ui or 9) / want - 1) < .046, c.ui, want)
    area, s = c.table_area(W, H), c.Schedule()
    s.update(lens.frame(im.crop, whole, "schedule", area=area), area)
    ok("  timetable", [c.look(n) for n in s.ordered()] == [c.look(n) for n, _ in STOPS] and s.complete, s.ordered(), s.complete)
    std = lens.whole(im.crop, whole)
    cards = c.find_cards(std)
    look = lens.frame(im.crop, whole, "cards")
    ok("  a second look at the cards is the same", c.find_cards(look) == cards and not overlay.moved(
        overlay.signature(std, cards), overlay.signature(look, cards)), cards, c.find_cards(look))
    t, rules, sure = c.read_quick(std, cards, {})
    ok("  what's valid", str(rules.today) == "2026-12-29" and [c.norm(a) for a in rules.allowed] == ["anytime", "offpeak"], rules)
    t = t if sure else c.read_ticket(std, cards)
    got = c.check(t, rules, s) if t else (None, [])
    ok("  ticket", got[0] == c.INVALID and got[1][0][0] == "Type" and len(got[1]) == 1, sure, got, t)
    ok("  without a slower second read", sure, cards, t)
    if got[1]:
        l, tp, r, b = lens.back("ticket", W, H, c.spots(got[1], t, cards, std.size)[0])
        x, y = W / 2 + 20 * n - 149.5 * size, H / 2 - 30 * size - 189.5 * size      # the ticket's corner
        ok("  points at the ticket type", x - 8 < l < x + 30 * size and y + 100 * size < tp < y + 150 * size, (l, tp, r, b), (x, y))
    ok("  Accept Ticket", c.is_prompt(lens.see(im.crop, whole, "buttons", c.prompt_box(W, H))))
    labels = [(l[2], l[3]) for l in c.ocr(lens.see(im.crop, whole, "buttons", keys.where(W, H)), scale=2)]
    cover = keys.edges(im.crop, whole)
    a = W / 2 - 9 * size, H - 7 * n - 34 * size, W / 2 + 125 * size, H - 7 * n
    ok("  the cover fits the button", cover and all(abs(x - y) < 12 * size + 3 for x, y in zip(cover, a)), cover, a)
    ok("  both buttons for the keys", keys.target(labels, keys.E) and keys.target(labels, keys.Q), labels)
    at_door = shown(ticket=False, message="Doors open")
    said = trip.Watch.read(lens.see(at_door.crop, whole, "message", trip.Watch.places(at_door.crop, whole)[0]))
    ok("  message at the top", trip.cue(said) == trip.OPEN, said)
    k = H / 1080
    w, h = int(384 * k), int(110 * k)
    x, y = overlay.spot("Bottom right", whole, w, h)
    ok("  our panel is clear of the list and the buttons", x + w <= W - 7 * n - 136 * size + 2 and x >= 0
       and (x >= W / 2 + 125 * size or y + h <= H - 7 * n - 34 * size), (x, y, w, h))
c.ui = c.px = 1.0
print("failed:", bad)
raise SystemExit(bool(bad))

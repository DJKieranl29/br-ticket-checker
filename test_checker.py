"""python test_checker.py [game capture ...]"""
import sys
from datetime import date
from PIL import Image
import checker as c

R = lambda **k: c.Rules(**{**dict(today=date(2026, 12, 28), returns_until=date(2027, 1, 27),
                                  allowed=["Anytime", "Off-Peak", "Super Off-Peak"]), **k})
S = c.Schedule()
S.rows = {t: c.Stop(n, True, {n}) for n, t in
          {"Worham": 1361, "Fleetwood": 1366, "Hulme Heath": 1380, "Wallsend": 1389}.items()}
S.top = S.bottom = True
S.links = {(1361, 1366), (1366, 1380), (1380, 1389)}
T = lambda **k: c.Ticket(**{**dict(kind="Super Off-Peak Single", origin="Fleetwood", dest="Wallsend",
                                   day=date(2026, 12, 28), first=False), **k})
cases = [
    ("good", T(), R(), c.VALID), ("misread letter", T(dest="Wallsencl"), R(), c.VALID),
    ("station not served", T(dest="Leaton"), R(), c.INVALID),
    ("not a station", T(dest="Any Permitted"), R(), c.CHECK),
    ("old date", T(day=date(2026, 12, 27)), R(), c.INVALID),
    ("type not listed", T(), R(allowed=["Anytime", "Off-Peak"]), c.INVALID),
    ("off-peak isn't super", T(kind="Off-Peak Single"), R(allowed=["Super Off-Peak"]), c.INVALID),
    ("1st phone ticket", c.parse_phone([(10, 116, "TICKET TYPE", (10, 110, 80, 122)),
        (10, 130, "Anytime Day Single 1st", (10, 124, 160, 136))], 298, 1), R(), c.CHECK),
    ("1st in first area", T(kind="Anytime Day Single 1st", first=True), R(first_area=True), c.VALID),
    ("advance not listed", T(kind="Advance Single"), R(), c.VALID),
    ("advance wrong day", T(kind="Advance Single", day=date(2026, 12, 27)), R(), c.INVALID),
    ("advance in red", T(kind="Advance Single"), R(blocked=["Advance"]), c.INVALID),
    ("type in red", T(), R(allowed=["Anytime"], blocked=["Super Off-Peak"]), c.INVALID),
    ("first only", T(), R(allowed=["First Class"]), c.INVALID),
    ("standard in first area", T(), R(first_area=True), c.INVALID),
    ("first in first area", T(first=True), R(first_area=True), c.VALID),
    ("class unknown in first area", T(first=None), R(first_area=True), c.CHECK),
    ("first only ok", T(first=True), R(allowed=["First Class"]), c.VALID),
    ("return in window", T(kind="Off-Peak Return", day=date(2027, 1, 27), dated="until"), R(), c.VALID),
    ("return past window", T(kind="Off-Peak Return", day=date(2027, 1, 28)), R(), c.INVALID),
    ("return expired", T(kind="Off-Peak Return", day=date(2026, 12, 20)), R(), c.INVALID),
    ("valid until today", T(kind="Off-Peak Return", dated="until"), R(), c.VALID),
    ("valid until yesterday", T(kind="Off-Peak Return", day=date(2026, 12, 27), dated="until"), R(), c.INVALID),
    ("valid on today", T(kind="Off-Peak Return", dated="on"), R(), c.VALID),
    ("valid on tomorrow", T(kind="Off-Peak Return", day=date(2026, 12, 29), dated="on"), R(), c.INVALID),
    ("anytime until later", T(kind="Anytime Return", day=date(2027, 1, 5), dated="until"), R(), c.VALID),
    ("on or until unreadable", T(kind="Off-Peak Return", day=date(2026, 12, 29)), R(), c.CHECK),
    ("anytime return later", T(kind="Anytime Return", day=date(2027, 1, 5)), R(), c.CHECK),
    ("fourthcard ok", T(discount="Young Adult", card="Young Adult", card_until=date(2027, 5, 24)), R(), c.VALID),
    ("fourthcard expired", T(discount="Young Adult", card="Young Adult", card_until=date(2026, 5, 24)), R(), c.INVALID),
    ("fourthcard not shown", T(discount="Network"), R(), c.INVALID),
    ("covered title, cut late", T(discount="Network", card="Network Fo...", card_until=date(2027, 5, 24)), R(), c.VALID),
    ("covered title, cut early", T(discount="Young Adult", card="Young...", card_until=date(2027, 5, 24)), R(), c.CHECK),
    ("covered title, wrong", T(discount="Young Adult", card="Netwo...", card_until=date(2027, 5, 24)), R(), c.INVALID),
    ("title hidden", T(discount="Network", card=c.HIDDEN, card_until=date(2027, 5, 24)), R(), c.CHECK),
    ("wrong fourthcard", T(discount="Young Adult", card="Senior", card_until=date(2027, 5, 24)), R(), c.INVALID),
    ("return cut short", T(kind="Anytime Day Retur", day=date(2027, 1, 5), dated="until"), R(), c.VALID),
    ("single cut short", T(kind="Anytime Day Sing"), R(), c.VALID),
    ("cut short but still not valid", T(kind="Off-Peak Retu"), R(allowed=["Anytime"]), c.INVALID),
    ("no rules", T(), c.Rules(), c.CHECK), ("backwards", T(origin="Wallsend", dest="Worham"), R(), c.CHECK),
]
bad = 0
for name, t, r, want in cases:
    got = c.check(t, r, S)
    bad += got[0] != want
    print("ok  " if got[0] == want else "FAIL", name, got)
import tempfile
from pathlib import Path
codes = c.Codes(Path(tempfile.mkdtemp()) / "codes.json")
P = lambda a, b, codes_=("AVH", "SPV"), **k: T(origin=a, dest=b, codes=codes_, **k)
codes.learn(P("Avonhill Silverton", "St Porthen, Victoria Road"))
once = dict(codes.known)
codes.learn(P("Avonhill Silveqton", "St P/rthen", more={"To": ["St Porthen, Victoria Road"]}))
codes.learn(P("Avonhill Silverton", ""))
jam = P("", "", joined=["Avonhill Silvertost Poathen, Victoria Road"])
codes.fix(jam)
half = c.Codes(codes.path)
del half.known["SPV"]
part = P("", "", joined=["Avonhill Silvertost Porthen, Victoria Road"])
half.fix(part)
clash = P("Avonhill Silverton", "Avonhill Silverton")
codes.fix(clash)
for name, good in (("code needs two tickets", not once), ("codes learned", len(codes.known) == 2),
                   ("codes saved", c.Codes(codes.path).known == codes.known),
                   ("jammed names split", (jam.origin, jam.dest) == ("Avonhill Silverton", "St Porthen, Victoria Road")),
                   ("one code known", part.origin == "Avonhill Silverton" and c.same(part.dest, "St Porthen, Victoria Road", 85)),
                   ("clear name beats code", clash.dest == "Avonhill Silverton")):
    bad += not good
    print("ok  " if good else "FAIL", name, "" if good else (once, codes.known, jam, part))
for name, want in (("Anytime Day Retur", "Anytime Day Return"), ("Super Off-Peak Re", "Super Off-Peak Return"), ("Off-Peak Retum 1st", "Off-Peak Return 1st"),
                   ("Advance Slngle", "Advance Single"), ("Off-peak Return", "Off-Peak Return"), ("OHf-Peak", "Off-Peak"),
                   ("Super OH-Peak", "Super Off-Peak"), ("Off.Peak", "Off-Peak"), *((k, k) for k in ("", "Anytime Day", "Off-Peak", "Super Off-Peak Return 1st",
                   "Advance Single", "Anytime Day Single 1st", "Super Off-Peak Single"))):
    good = c.proper_kind(name) == want
    bad += not good
    print("ok  " if good else "FAIL", f"type {name!r}", "" if good else c.proper_kind(name))
# a card whose fine stripes come out in two shades is still found whole
from PIL import ImageDraw
A, B = (214, 222, 190), (190, 206, 170)
for one, two in ((A, B), (B, A)):
    im = Image.new("RGB", (1920, 1080), (40, 42, 50))
    d = ImageDraw.Draw(im)
    d.rectangle((840, 340, 1139, 507), fill=one)
    d.rectangle((840, 340, 879, 507), fill=two)
    got = c.find_cards(im)
    good = len(got) == 1 and abs(got[0][0] - 840) <= 4 and abs(got[0][2] - 1140) <= 4
    bad += not good
    print("ok  " if good else "FAIL", "two shades, one card", "" if good else got)
d.rectangle((1140, 340, 1500, 507), fill=A)
got = c.find_cards(im)
good = all(r - l <= 364 for l, _, r, _ in got)
bad += not good
print("ok  " if good else "FAIL", "but not run into something else bright", "" if good else got)
for p in sys.argv[1:]:
    im = Image.open(p).convert("RGB")
    s = c.Schedule(); s.update(im); r = c.read_rules(im)
    boxes = c.find_cards(im); t = c.read_ticket(im, boxes)
    print("\n" + p[-20:], "prompt", c.ticket_prompt(im), boxes); print(t); print(r)
    print(s.train, s.ordered(), "top", s.top, "bottom", s.bottom, "unread", s.unreadable)
    if t: print(c.check(t, r, s))
sys.exit(bad)

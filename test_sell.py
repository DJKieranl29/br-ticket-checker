"""Tests for the roleplay ticket machine. Run: python test_sell.py"""
from PIL import Image

import checker as c
import overlay
import panel
import sell
from pretend import screen
from store import Settings

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


stops = ["Norrington", "Freston Junction", "Leaton", "Belmond Green", "Avonhill Silverton"]
t = {"from": "Leaton", "to": "Mereford", "allowed": ["Anytime", "Off-Peak"], "today": "2026-12-29", "card": "Senior",
     "card_until": "2027-01-01", "first": False, "first_area": False}
s = sell.Sale(t, stops, "Freston Junction")
ok("starts from their ticket, to the end of the line", (stops[s.a], stops[s.b]) == ("Leaton", "Avonhill Silverton"))
ok("only sells what's valid today", s.kinds == ["Anytime", "Off-Peak"] and s.kind == "Off-Peak", s.kinds)
ok("takes a Fourthcard that's in date", s.card and not sell.Sale({**t, "card_until": "2026-12-28"}, stops).card)
s = sell.Sale(None, stops, "Freston Junction")
ok("no ticket: from where you are", stops[s.a] == "Freston Junction" and s.kinds == ["Anytime"])
good = True
for end, way in [("a", 1)] * 9 + [("b", -1)] * 9 + [("b", 1)] * 9 + [("a", -1)] * 9:
    s.step(end, way)
    good = good and 0 <= s.a < s.b < len(stops)
ok("never sells a trip backwards or to nowhere", good)
cheap = s.price
s.card = True
ok("a Fourthcard makes it cheaper", 0 < s.price < cheap)
ok("only First Class where that's all that's valid", sell.Sale({**t, "first_area": True}, stops).first)
ok("works before the timetable's been read", len(sell.Sale(t, []).stops) > 60)
ok("off unless you turn it on", Settings.DEFAULTS["sell"] is False)

hot = lambda kind, **k: panel.render(kind, kind, ["Date: old"], flag=False, **k)[1]
ok("the button is only on invalid tickets, when it's on", "sell" in hot("INVALID", sell=True) and "sell" not in hot("INVALID")
   and "sell" not in hot("VALID", sell=True) and "sell" not in hot("CHECK", sell=True))
buttons = {p: set(sell.draw(s, p)[1]) for p in ("pick", "pay", "wait", "print", "done")}
ok("every screen can be closed", all("close" in b for b in buttons.values()))
ok("every button is inside the machine", all(0 <= l < r <= sell.W and 0 <= t_ < b <= sell.H for p in buttons for l, t_, r, b in sell.draw(s, p)[1].values()))

# the reader mustn't take the ticket it prints for a passenger's
clean = screen()
W, H = clean.size
pic = sell.draw(s, "done", 1.0, 1.0, paper=sell.printed(s))[0]


class Table:
    cover = None


good, table = [], Table()
for x, y in ((W - 328, 60), (700, 300), (300, 400)):
    im = clean.copy()
    im.paste(pic, (x, y))
    plain = clean.copy()
    plain.paste((24, 26, 32), (x, y, x + pic.width, y + pic.height))
    table.cover = (x, y, x + pic.width, y + pic.height)
    got = overlay.Eyes(lambda box: im.crop(box), table)((0, 0, W, H))
    good.append(got.tobytes() == plain.tobytes())
    if x == W - 328:
        boxes = c.find_cards(got)
        ok("the passenger's ticket is still read beside it", boxes == c.find_cards(clean) and boxes, boxes)
ok("the reader never sees the machine", all(good), good)
table.cover = (-500, -500, -100, -100)
ok("or notices it off the game", overlay.Eyes(lambda box: clean.crop(box), table)((0, 0, W, H)).tobytes() == clean.tobytes())
ok("knows when it's over a card", overlay.touches((10, 10, 50, 50), (100, 0, 900, 900), (140, 40, 300, 300))
   and not overlay.touches((10, 10, 50, 50), (100, 0, 900, 900), (151, 0, 300, 300)))
print("failed:", bad)
raise SystemExit(bool(bad))

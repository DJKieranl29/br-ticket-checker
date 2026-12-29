"""Tests for the ticket record. Run: .venv\\Scripts\\python test_store.py"""
import tempfile
from datetime import datetime
from pathlib import Path

from PIL import Image

from store import Journeys, Tickets

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


d, im = Path(tempfile.mkdtemp()), Image.new("RGB", (320, 180), "red")
new = lambda: Tickets(d / "t.json", d / "shots", lambda: datetime(2026, 12, 29, 5, 30))
T, e = new(), lambda v: {"verdict": v, "why": ["Date: x"] if v == "INVALID" else []}
a = T.put(None, e("CHECK"), im)
ok("the same open ticket is updated", T.put(a, e("VALID"), im) == a and len(T.all) == 1 and T.all[0]["history"] == ["CHECK", "VALID"])
b = T.put(None, e("INVALID"), im)
ok("two in the same second stay apart", a != b and len(T.all) == 2, a, b)
T.mark(a, "Should be invalid", "wrong day")
T.put(a, e("VALID"), im)
ok("a mark survives an update", T.get(a)["wrong"] == "Should be invalid" and T.get(a)["note"] == "wrong day")
T.mark(b, note="hm")
ok("a note alone doesn't change the mark", T.get(b)["wrong"] == "" and T.get(b)["note"] == "hm")
T.later.submit(int).result()
ok("pictures saved", (d / "shots" / f"{a}.webp").exists() and (d / "shots" / f"{b}.webp").exists())
ok("remembered after a restart", new().get(a)["note"] == "wrong day")
g = T.put(None, e("INVALID"), im)
T.judged(g, "Ticket Falsely Accepted", ["Destination not served by train"])
ok("we said invalid: your slip, not ours", T.get(g)["game"]["why"] and T.get(g)["wrong"] == "")
h = T.put(None, e("VALID"), im)
T.judged(h, "Ticket Falsely Accepted", [])
ok("we said valid: marked wrong for us", T.get(h)["wrong"] == "Should be invalid")
T.all[:] = [t for t in T.all if t["id"] in (a, b)]
T.KEEP, tick = 3, iter(range(31, 60))
T.clock = lambda: datetime(2026, 12, 29, 5, next(tick))
ids = [T.put(None, e("VALID"), im) for _ in range(4)]
T.later.submit(int).result()
ok("oldest dropped, marked ones kept", T.get(a) and not T.get(b) and not (d / "shots" / f"{b}.webp").exists() and len(T.all) == 3, [t["id"] for t in T.all])
J = Journeys(d / "j.json", lambda: datetime(2026, 12, 29, 5, 30))
J.score(4000)
J.arrived("T", "B", None, ("A", "D"))
J.score(4010); J.score(4025)
ok("points go to the journey", J.open["points"] == 25 and J.earned == 25, J.open)
J.score(4825); J.score(4025)
ok("a misreading is undone", J.open["points"] == 25 and J.earned == 25, J.open)
J.score(3000); J.score(3005); J.score(30050)
ok("spending and silly leaps don't count", J.open["points"] == 30, J.open)
J.left("T", "B", None, ("D", "A"))
ok("from and to are kept", (J.open["from"], J.open["to"]) == ("A", "D"), J.open)
J.finish(); J.score(30060)
ok("points paid at the very end still count", J.all[-1]["points"] == 40, J.all)
print("failed:", bad)

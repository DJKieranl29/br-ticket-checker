"""Tests for the small pop-ups. Run: .venv\\Scripts\\python test_notice.py"""
import tempfile
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path

import checker as c
import notice
from store import Journeys, passengers

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


t, went, game = [1000.0], [], (-9000, -9000, -7080, -7920)          # off the screen
clock = lambda: t[0]
notice.system.back_to_game = lambda: None
root = tk.Tk()
root.withdraw()
press = lambda b: b.event_generate("<Button-1>")

# ---------- an update ----------
p = notice.Update(root, lambda: went.append(1), clock=clock)
p.tick("", False, game)
ok("no update, nothing shown", not p.win)
p.tick("v9.9.9", True, game)
ok("not while a ticket's open", not p.win)
p.tick("v9.9.9", False, game)
ok("an update shows", p.win)
t[0] += 29
p.tick("v9.9.9", False, game)
ok("still there after 29 seconds", p.win)
t[0] += 2
p.tick("v9.9.9", False, game)
ok("gone after 30", not p.win)
t[0] += 28 * 60
p.tick("v9.9.9", False, game)
ok("not back too early", not p.win)
t[0] += 2 * 60
p.tick("v9.9.9", False, game)
ok("back after half an hour", p.win)
root.update()
press(p.no)
ok("Dismiss closes it", not p.win and not went)
t[0] += 1801
p.tick("v9.9.9", False, game)
root.update()
press(p.yes)
ok("Update now updates", not p.win and went == [1])

# ---------- the timetable ----------
s, a = c.Schedule(), notice.Scroll(root, clock)
a.tick(s, False, game)
t[0] += 60
a.tick(s, False, game)
ok("no reminder in a menu", not a.win)
a.tick(s, True, game)
ok("not straight away", not a.win)
t[0] += 7
a.tick(s, True, game)
ok("asks to open the timetable", a.win and a.title == "Open the timetable")
s.train, s.top = "2K58", True
s.rows = {10: c.Stop("Leaton", True, {"Leaton"}), 14: c.Stop("Worham", True, {"Worham"})}
a.tick(s, True, game)
t[0] += 7
a.tick(s, True, game)
ok("then to scroll it", a.win and a.title == "Scroll the timetable" and a.text.cget("text").startswith("2 stops"))
root.update()
press(a.no)
t[0] += 60
a.tick(s, True, game)
ok("dismissed: leaves you alone", not a.win)
s.train = "1B22"
a.tick(s, True, game)
ok("another train asks again", a.win)
s.bottom, s.links = True, {(10, 14)}
a.tick(s, True, game)
ok("gone once every stop is read", s.complete and not a.win)

# ---------- the end of a route ----------
when = [datetime(2026, 12, 30, 2, 0)]
j = Journeys(Path(tempfile.mkdtemp()) / "j.json", lambda: when[0])
j.score(100)
j.arrived("2K58", "Leaton", None, ("Leaton", "Worham"))
for v in ("VALID", "VALID", "INVALID", "CHECK"):
    j.ticket("2K58", v)
j.complete()
ok("no summary after one stop", j.done is None)
when[0] += timedelta(minutes=12)
j.score(140)
j.arrived("2K58", "Worham", 90, ("Leaton", "Worham"))
j.complete()
got = {name: value for name, value, _ in notice.totals(j.done, 1)}
ok("passengers", passengers(j.done) == 4 and passengers({"valid": 3, "invalid": 2}) == 5)
ok("the totals", got == {"Points earned": "40", "Passengers": "4", "Valid": "2", "Invalid": "1", "Stops": "2", "Time": "12 min",
                         "Average run": "1:30", "Average guarding": "-", "Couldn't read": "1", "Told off": "1"}, got)
e = notice.Summary(root, clock)
e.tick(j.done, 1, False, game)
ok("the summary shows", e.win)
j.score(165)                                            # paid a moment later
e.tick(j.done, 1, False, game)
ok("and keeps up with the points", e.values[0].cget("text") == "65")
t[0] += 46
e.tick(j.done, 1, False, game)
e.tick(j.done, 1, False, game)
ok("goes away, and only shows once", not e.win)
j.done = None
j.finish()
ok("the train leaving doesn't repeat it", j.done is None)
j.arrived("1B22", "Leaton", None)
j.arrived("1B22", "Rowton", 60)
j.finish()
ok("ended early: still a summary", j.done and j.done["train"] == "1B22")

# ---------- reporting a ticket ----------
class Kept:
    t = {"id": "1", "verdict": "VALID", "wrong": "Something else"}
    mark = lambda self, tid, what: self.t.update(wrong=what)
    get = lambda self, tid: self.t


sent = []
r = notice.Report(root, Kept(), sent.append, clock)
r.ask(Kept.t, game)
root.update()
ok("a valid one can only be invalid, or something else", list(r.picks) == ["Should be invalid", "Something else"])
press(r.no)
ok("marking it sends nothing", not r.win and not sent)
r.ask(Kept.t, game)
root.update()
press(r.picks["Should be invalid"])
ok("reporting marks it and opens the report", not r.win and sent and sent[0]["wrong"] == "Should be invalid")
r.ask({**Kept.t, "verdict": "CHECK"}, game)
ok("one it couldn't read could be either", list(r.picks) == ["Should be valid", "Should be invalid"])
t[0] += 31
r.run_down()
ok("and it goes away by itself", not r.win and len(sent) == 1)
print("failed:", bad)

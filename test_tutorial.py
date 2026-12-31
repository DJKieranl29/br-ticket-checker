"""Tests for the tutorial. Run: .venv\\Scripts\\python test_tutorial.py"""
import tempfile
import time
import tkinter as tk
from pathlib import Path

import notice
import system
import tutorial
from store import Settings

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


settings = Settings(Path(tempfile.mkdtemp()) / "s.json")
Lesson = tutorial.Lesson


def finished(l):
    """Next is offered, not Skip, and pressing it moves on."""
    was = l.at
    return l.ticked and not l.press("next") and l.at == was + 1


# ---------- guard ----------
l = Lesson("Guard", settings)
l.key("E")
ok("E does nothing on the first step", not l.done)
ok("only the end closes it", not l.press("cog") and finished(l))
for _ in range(3):
    l.scroll(1)
ok("not every stop read yet", not l.ticked)
l.scroll(9)
ok("scrolled to the bottom", finished(l))
l.key("Q")
ok("Q isn't how you accept", not l.ticked)
l.key("E")
ok("E accepts", finished(l))
l.press("E")
ok("clicking works too", finished(l))
l.key("E")
ok("E doesn't work while guarding", not l.ticked)
l.key("Q")
ok("Q cancels", finished(l))
ok("the end", l.name == "end" and l.press("next"))
l = Lesson("Guard", settings)
ok("steps can be skipped", not l.press("next") and l.at == 1 and not l.done)
l.press("back")
ok("and gone back to", l.at == 0)
ok("skipping it all closes it", l.press("close"))

# ---------- driver ----------
l = Lesson("Driver", settings)
l.drive(1)
ok("too far for the card", not l.ticked)
l.drive(3)
ok("the card comes up at 0.40", finished(l) and l.miles <= .4)
for name in ("stop", "pass"):
    l.press(f"card {name}")
ok("one colour to go", not l.ticked)
l.press("card here")
ok("all the colours", finished(l))
l.press("near 0.5")
ok("changes the real setting", settings["driver_near"] == .5 and finished(l))
l.press("chip")
ok("switching", finished(l) and l.name == "end")

# ---------- how to guard ----------
l, order = tutorial.Doors(settings), ("you", "unlock", "local", "you", "left", "right", "open", "close", "lights", "you", "local", "buzz")
l.press("unlock")
ok("can't unlock it from down the train", l.name == "walk" and l.nudge.startswith("Not yet"))
l.press("you")
l.press("unlock")
ok("nor while walking there", l.name == "walk")
l.wait(tutorial.WALK)
ok("there now", l.name == "unlock" and not l.nudge)
for i, right in enumerate(order[1:]):
    was, waits = l.at, {"close": tutorial.BOARD, "lights": tutorial.SLOW[-1]}.get(right)
    for wrong in set(order) - {right} - ({"left"} if right == "right" else {"right"} if right == "left" else set()):
        l.press(wrong)
    ok(f"only {right} will do for step {i + 1}", l.at == was)
    if waits:
        l.press(right)
        ok("and not too soon", l.at == was and l.nudge.startswith("Not yet"), l.nudge)
        l.wait(waits)
    l.press(right)
    ok("done", l.at == was + (right != "left") and not l.nudge, l.at, l.nudge)
l.press("you")
ok("told to stay at the door", l.name == "stay" and l.nudge)
l.wait(tutorial.AWAY)
ok("until the train's away", l.name == "end" and len(l.done) == len(l.steps) - 1 and not any(l.lit()))
l.press("again")
ok("it can be done again", l.at == 0 and not l.done and not l.looked)
for step in l.steps:
    ok(f"draws {step[0]}", "next" in tutorial.draw(l, 1)[1])
    if step[0] != "end":
        l.press("next")
ok("and closed", l.press("next"))

# ---------- moved your HUD ----------
l = tutorial.Moved(settings)
l.press("part Ticket")
ok("only what's moved needs fixing", l.name == "map" and l.nudge)
for name in ("map", "debug", "over", "pick", "draw"):
    ok(f"{name} moves it on", l.name == name and name in tutorial.draw(l, 1)[1] and not l.press(name) and l.name != name)


def drag(*box):
    l.drag(*box[:2], "down")
    l.drag(200, 200, "move")
    l.drag(*box[2:], "up")
    return l.name


a, t, b, e = tutorial.NOW
ok("a click isn't a box", drag(a, t, a + 2, t + 1) == "box" and l.nudge.startswith("Too small"))
ok("nor one that misses some", drag(a + 30, t, b, e) == "box" and "outside" in l.nudge)
ok("nor one that's far too big", drag(0, 0, 500, 200) == "box" and l.nudge.startswith("Too loose"))
ok("a good one is kept, drawn backwards too", drag(b + 5, e + 5, a - 5, t - 5) == "finish" and not l.nudge)
ok("Done finishes it", not l.press("finish") and l.name == "end" and "fix" in tutorial.draw(l, 1)[1])

# ---------- every page draws ----------
for mode in ("Guard", "Driver"):
    l = Lesson(mode, settings)
    for i, step in enumerate(l.steps):
        for done in (False, True):
            l.at, l.done = i, {step[0]} if done else set()
            pic, hot = tutorial.draw(l, 1)
            inside = all(0 <= a < c <= pic.width and 0 <= b < d <= pic.height for a, b, c, d in hot.values())
            ok(f"{mode} {step[0]}{' done' if done else ''}", inside and "next" in hot, hot)

# ---------- the window ----------
down = set()
system.held, system.back_to_game = lambda key: key in down, lambda: None
root = tk.Tk()
root.withdraw()
t = tutorial.Tutorial(root, settings)


def spin(s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        root.update()
        time.sleep(.01)


down.add(system.E)
t.show("Guard", (-9000, -9000, -7080, -7920))
t.lesson.at = 2
spin(.2)
ok("a key already held doesn't count", not t.lesson.ticked)
down.clear()
spin(.15)
t.away = True
spin(.1)
down.add(system.E)
spin(.15)
ok("nor one for a real ticket", not t.lesson.ticked)
down.clear()
spin(.15)
t.away = False
down.add(system.E)
spin(.15)
ok("a real press does", t.lesson.ticked)
t.finish()
ok("won't come up again", not t.win and settings["taught_guard"] and not settings["taught_driver"])

# ---------- the shortcut question ----------
made, after = [], []
notice.shortcut.desktop, notice.shortcut.pin = lambda: made.append("desktop"), lambda: made.append("pin")
s = notice.Shortcuts(root, settings)
s.show((-9000, -9000, -7080, -7920), lambda: after.append(1))
root.update()
s.desk[0].event_generate("<Button-1>")
s.bar_[0].event_generate("<Button-1>")
ok("both can be picked", made == ["desktop", "pin"] and s.desk[1].cget("text") == "Added" and not after)
s.no.event_generate("<Button-1>")
ok("Done remembers, and carries on", settings["shortcuts"] and after == [1] and not s.win)


def refuse():
    raise PermissionError


notice.shortcut.desktop = refuse
s.show((-9000, -9000, -7080, -7920))
s.desktop()
ok("says when it's not allowed", s.desk[1].cget("text") == "Didn't work")
print("failed:", bad)

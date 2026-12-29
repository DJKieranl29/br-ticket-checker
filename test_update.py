"""Tests for updating, on throwaway repositories. Run: .venv\\Scripts\\python test_update.py"""
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import update as U

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


d = Path(tempfile.mkdtemp())


def git(at, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=at, check=True, capture_output=True, text=True).stdout.strip()


git(d, "init", "-q", "--bare", "-b", "main", "hub")
git(d, "clone", "-q", "hub", "dev")
dev, app = d / "dev", d / "app"


def push(name="overlay.py", text="x = 1\n"):
    (dev / name).write_text(text)
    git(dev, "add", "."); git(dev, "commit", "-qm", "c"); git(dev, "push", "-q", "origin", "HEAD:main")
    return git(dev, "rev-parse", "HEAD")


(dev / ".gitignore").write_text("settings.json\n*.log\nupdate_skipped.txt\n__pycache__/\n")
push()
git(d, "clone", "-q", "hub", "app")
(app / "settings.json").write_text("mine")
up = U.Updater(app)
head = lambda: git(app, "rev-parse", "HEAD")
ok("nothing new", up.look() == ("", "Up to date") and not up.apply())
new = push(text="x = 2\n")
ok("sees a new version", up.look() == (new, "Update ready"), up.look())
ok("updates", up.apply() and head() == new and (app / "overlay.py").read_text() == "x = 2\n")
ok("your files are left alone", (app / "settings.json").read_text() == "mine")
good, broken = new, push(text="x = (\n")
ok("a broken version is undone", not up.apply() and head() == good and (app / "overlay.py").read_text() == "x = 2\n")
ok("and not tried again", up.look()[0] == "" and "didn't work" in up.look()[1], up.look())
new = push(text="x = 3\n")
ok("the fix after it goes in", up.apply() and head() == new)
newer = push(text="x = 4\n")
(app / "overlay.py").write_text("x = 'my edit'\n")
ok("edited files are never overwritten", not up.apply() and head() == new and "my edit" in (app / "overlay.py").read_text(), up.look())
git(app, "checkout", "-q", "overlay.py")
git(app, "remote", "set-url", "origin", str(d / "gone"))
ok("no connection: carries on", not up.apply() and up.look() == ("", "Couldn't reach GitHub"), up.look())
git(app, "remote", "set-url", "origin", str(d / "hub"))
ok("not from git: carries on", not U.Updater(d).apply())

playing, on, restarts, stop = [True], [True], [], threading.Event()
t = U.Checker(stop, lambda: on[0], lambda: playing[0], lambda: restarts.append(1), up, every=.5, idle=2)
t.start()
time.sleep(5)
ok("while Roblox is open: found, but no restart", t.ready == newer and not restarts, t.said)
playing[0], on[0] = False, False
time.sleep(3.5)
ok("turned off: no restart", not restarts)
on[0] = True
end = time.monotonic() + 12
while not restarts and time.monotonic() < end:
    time.sleep(.1)
time.sleep(1.5)
ok("Roblox closed: restarts once", restarts == [1], restarts)
stop.set()
print("failed:", bad)

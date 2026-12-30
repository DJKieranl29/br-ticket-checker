"""Tests for updating, on throwaway repositories. Run: .venv\\Scripts\\python test_update.py"""
import hashlib
import http.server
import json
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
began = time.monotonic()
while not t.ready and time.monotonic() < began + 40:       # a busy computer can take a while
    time.sleep(.1)
print(f"     found it in {time.monotonic() - began:.1f} s")
time.sleep(3)                                           # longer than idle, so it would have restarted by now
ok("while Roblox is open: found, but no restart", t.ready == newer and not restarts, t.said)
playing[0], on[0] = False, False
time.sleep(3.5)
ok("turned off: no restart", not restarts)
on[0] = True
end = time.monotonic() + 40
while not restarts and time.monotonic() < end:
    time.sleep(.1)
time.sleep(1.5)
ok("Roblox closed: restarts once", restarts == [1], restarts)
stop.set()

# ---------- the .exe and its releases, from a pretend GitHub ----------
site, got = d / "site", d / "exe"
site.mkdir(); got.mkdir()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(site), **k)

    def log_message(self, *a):
        pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
threading.Thread(target=web.serve_forever, daemon=True).start()
at = f"http://127.0.0.1:{web.server_port}/"


def release(tag, body, digest=None):
    (site / U.FILE).write_bytes(body)
    asset = {"name": U.FILE, "browser_download_url": at + U.FILE, "digest": digest or "sha256:" + hashlib.sha256(body).hexdigest()}
    (site / "latest.json").write_text(json.dumps({"tag_name": tag, "assets": [asset]}))


exe = got / U.FILE
exe.write_bytes(b"one")
U.Release.auto = True                               # a Mac only tells you, but the rest still has to work
rel = lambda works=True, v="1.0.0", where="latest.json": U.Release(exe, v, got, at + where, lambda f: works)
release("v1.0.0", b"one")
ok("exe: same version, nothing to do", rel().look() == ("", "Up to date") and not rel().apply())
release("v0.9.9", b"old")
ok("exe: never goes back", rel().look()[0] == "")
release("v1.0.10", b"two")
ok("exe: 1.0.10 is newer than 1.0.9", rel(v="1.0.9").look() == ("v1.0.10", "Update ready"))
release("v1.1.0", b"bad", "sha256:" + "0" * 64)
ok("exe: a damaged download is refused", not rel().apply() and exe.read_bytes() == b"one" and not rel().new.exists())
release("v1.1.0", b"broken")
ok("exe: one that won't run is refused", not rel(False).apply() and exe.read_bytes() == b"one")
ok("exe: and not tried again", not rel().look()[0] and "didn't work" in rel().look()[1])
release("v1.1.1", b"two")
ok("exe: a good one goes in", rel().apply() and exe.read_bytes() == b"two" and rel().old.read_bytes() == b"one")
ok("exe: the old one is tidied up next time", not rel(v="1.1.1").apply() and not rel().old.exists())
ok("exe: no connection, carries on", not rel(where="gone").apply() and rel(where="gone").look()[1] == "Couldn't reach GitHub")
print("failed:", bad)

"""Updates a real Mac app from a pretend GitHub. Run: python test_macupdate.py signed.app newer.app unsigned.app stranger.app"""
import hashlib
import http.server
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
from pathlib import Path

import update as U

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more), flush=True)


signed, newer, unsigned, stranger = (Path(p).resolve() for p in sys.argv[1:5])
d = Path(tempfile.mkdtemp()).resolve()
site, home, data = d / "site", d / "Applications", d / "data"
for folder in (site, home, data):
    folder.mkdir()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(site), **k)

    def log_message(self, *a):
        pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
threading.Thread(target=web.serve_forever, daemon=True).start()
at = f"http://127.0.0.1:{web.server_port}/"
app = home / "Ticket checker.app"


def offer(new):
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(new), str(site / U.FILE)], check=True)
    digest = hashlib.sha256((site / U.FILE).read_bytes()).hexdigest()
    (site / "latest.json").write_text(json.dumps({"tag_name": "v99.0.0", "assets": [
        {"name": U.FILE, "browser_download_url": at + U.FILE, "digest": "sha256:" + digest}]}))


def have(old):
    shutil.rmtree(home); home.mkdir()
    (data / "update_skipped.txt").unlink(missing_ok=True)
    subprocess.run(["ditto", str(old), str(app)], check=True)
    return U.MacRelease(app / "Contents/MacOS/ticket-checker", "1.0.0", data, at + "latest.json")


version = lambda: plistlib.loads((app / "Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]
log = lambda: (data / "updates.log").read_text() if (data / "updates.log").exists() else ""

offer(newer)
up = have(signed)
was = up.rule
ok("signed: updates by itself", up.auto and up.can and "certificate" in was, was)
ok("signed: goes in", up.apply() and version() == "99.0.0", version(), log())
again = U.MacRelease(up.exe, "99.0.0", data, at + "latest.json")
ok("macOS sees the same app, so permissions stay", again.rule == was, again.rule)
ok("still whole", subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)]).returncode == 0)
again.apply()
ok("nothing left behind", [p.name for p in home.iterdir()] == [app.name] and not (data / "update.zip").exists(), list(home.iterdir()), list(data.iterdir()))

U.EXE, sys.executable = True, str(again.exe)
U.relaunch("--restart")
running = lambda: subprocess.run(["pgrep", "-f", str(again.exe)], capture_output=True).returncode == 0
end = time.monotonic() + 30
while not running() and time.monotonic() < end:
    time.sleep(.5)
ok("starts again after", running())
subprocess.run(["pkill", "-f", str(again.exe)])

offer(stranger)
up = have(signed)
ok("one signed by someone else is refused", not up.apply() and version() != "99.0.0" and "someone else" in log(), log())
offer(newer)
up = have(unsigned)
ok("unsigned: not by itself", not up.auto and up.can and not up.apply() and version() != "99.0.0")
ok("unsigned: when you press the button", up.apply(True) and version() == "99.0.0", log())
os.chmod(home, 0o555)
ok("somewhere it can't write: says so", not U.MacRelease(up.exe, "1.0.0", data).can)
os.chmod(home, 0o755)
try:
    U.Release._open(U.LATEST, 20).close()
    said = "yes"
except urllib.error.HTTPError as e:                     # it answered, so the connection's fine
    said = "yes, but too many have asked from here" if e.code in (403, 429) else repr(e)
except OSError as e:
    said = repr(e)
print("    GitHub:", said)
ok("reaches the real GitHub", said.startswith("yes"), said)
print("failed:", bad)
sys.exit(bad > 0)

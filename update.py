"""Keeps the checker up to date from GitHub: the .exe from its releases, a git copy from the code.

Updates go in when the program starts, before anything else is loaded. While it runs it only looks,
and restarts itself once Roblox has been closed, or when you press Update now.
"""
import ctypes
import hashlib
import json
import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from paths import ASSETS as HERE
from paths import DATA, EXE
from version import VERSION

LATEST = "https://api.github.com/repos/DJKieranl29/br-ticket-checker/releases/latest"
PAGE = "https://github.com/DJKieranl29/br-ticket-checker/releases/latest"
MAC = sys.platform == "darwin"
FILE = "br-ticket-checker.exe" if not MAC else f"br-ticket-checker-mac-{'apple' if platform.machine() == 'arm64' else 'intel'}.zip"
CERTS = "/etc/ssl/cert.pem" if MAC else None         # who to trust: the app has no list of its own there
HIDE = 0 if MAC else 0x08000000                     # no black window flashing up on Windows
NEEDS = "requirements.txt"
QUIET = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "PYTHONUTF8": "1",
         "PYTHONDONTWRITEBYTECODE": "1"}


def write_log(folder, text):
    try:
        with open(folder / "updates.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%d %b %H:%M:%S}  {text}\n")
    except OSError:
        pass


def fresh():
    """Surroundings for starting another copy, so it doesn't share the unpacked files of this one."""
    return {**{k: v for k, v in os.environ.items() if not k.startswith("_PYI")}, "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def relaunch(*how):
    """Start again, updating first unless that's just been done."""
    if EXE and MAC:                                 # as if you'd opened it, so macOS knows whose permissions to use
        subprocess.Popen(["open", "-n", str(Path(sys.executable).parents[2]), "--args", *(how or ("--update",))])
        return
    if EXE:
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen([sys.executable] + ([] if EXE else [str(HERE / "start.py")]) + list(how or ("--update",)), cwd=DATA if EXE else HERE,
                     env=fresh())


def number(tag):
    """"v1.2.0" as something that can be compared, or () if it isn't a version."""
    return tuple(int(n) for n in tag.lstrip("v").split(".")) if re.fullmatch(r"v?\d+(\.\d+)+", tag) else ()


heard = None                                        # the starting window's say(), once it's up


def say(text=None, part=None):
    """Say what's happening on the starting window, or close the picture the .exe shows while it unpacks."""
    if heard and text:
        heard(text, part)
        return
    try:
        import pyi_splash                               # only there inside the .exe
        pyi_splash.update_text(text) if text else pyi_splash.close()
    except Exception:
        pass


class Release:
    """Updates the .exe from the newest release."""
    auto = can = True                               # whether it updates by itself, and whether it can when you ask

    def __init__(self, exe=None, version=VERSION, data=DATA, latest=LATEST, test=None):
        self.exe, self.now, self.data, self.latest = Path(exe or sys.executable), version, Path(data), latest
        self.new, self.old = self.exe.with_suffix(".new.exe"), self.exe.with_suffix(".old.exe")
        self.skip = self.data / "update_skipped.txt"
        self.test = test or self._test
        self.found = None

    def log(self, text):
        write_log(self.data, text)

    def version(self):
        return self.now

    @staticmethod
    def _open(url, wait):
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "br-ticket-checker"}), timeout=wait,
                                      context=ssl.create_default_context(cafile=CERTS) if CERTS else None)

    def look(self):
        """(the newer version or "", what to tell you)"""
        self.found = None
        try:
            with self._open(self.latest, 10) as r:
                got = json.load(r)
            tag = got["tag_name"]
            file = next((a for a in got["assets"] if a["name"] == FILE), None)
        except (OSError, ValueError, KeyError, TypeError):
            return "", "Couldn't reach GitHub"
        if not number(tag) or number(tag) <= number(self.now):
            return "", "Up to date"
        if not file or not str(file.get("digest", "")).startswith("sha256:"):
            return "", "Up to date"                     # the release is still being put together
        try:
            if self.skip.read_text().strip() == tag:
                return "", "The latest version didn't work, waiting for the next"
        except OSError:
            pass
        self.found = file["browser_download_url"], file["digest"][7:].lower()
        return tag, "Update ready"

    def tidy(self):
        for left in (self.old, self.new):
            try:
                left.unlink(missing_ok=True)
            except OSError:
                pass                                    # the last one is still closing: next time

    def swap(self):
        self.exe.replace(self.old)                      # Windows lets a running .exe be renamed, not replaced
        try:
            self.new.replace(self.exe)
        except OSError:
            self.old.replace(self.exe)
            raise

    def apply(self, asked=False):
        """Swap this copy for the newest one, once it's proved to work. True if it changed. asked: you pressed the button."""
        if not (self.auto or asked and self.can):
            return False
        self.tidy()
        tag, said = self.look()
        if not tag:
            if said != "Up to date":
                self.log(said)
            return False
        say(f"Downloading {tag}...", .15)
        try:
            seen, have = hashlib.sha256(), 0
            with self._open(self.found[0], 30) as r, open(self.new, "wb") as f:
                while part := r.read(1 << 18):
                    seen.update(part)
                    f.write(part)
                    have += len(part)
                    if r.length is not None:            # what's still to come
                        done = have / (have + r.length)
                        say(f"Downloading {tag}... {done:.0%}", .15 + .6 * done)
        except OSError as e:
            self.log(f"couldn't download {tag}: {e}")
            self.new.unlink(missing_ok=True)
            return False
        if seen.hexdigest() != self.found[1]:
            self.log(f"{tag} didn't download properly, kept {self.now}")
            self.new.unlink(missing_ok=True)
            return False
        say("Checking the update works...", .8)
        if not self.test(self.new):
            self.log(f"{tag} didn't work, kept {self.now}")
            self.skip.write_text(tag)
            self.new.unlink(missing_ok=True)
            return False
        try:
            self.swap()
        except OSError as e:
            self.log(f"couldn't swap in {tag}: {e}")
            if MAC:                                     # macOS won't have it, so don't keep restarting to try
                self.skip.write_text(tag)
            return False
        self.log(f"updated {self.now} to {tag}")
        return True

    def _test(self, exe):
        try:
            return subprocess.run([str(exe), "--selftest"], env={**fresh(), "PYINSTALLER_SUPPRESS_SPLASH_SCREEN": "1"}, timeout=120, creationflags=HIDE).returncode in (0, 3)
        except (OSError, subprocess.TimeoutExpired):
            return False


class MacRelease(Release):
    """Updates the Mac app. macOS ties the permissions you gave it to who signed it, so it only goes in by itself
    when it's signed by the same certificate as this one. Otherwise it waits to be asked."""
    ID = "io.github.djkieranl29.br-ticket-checker"

    def __init__(self, exe=None, *a, **k):
        super().__init__(exe, *a, **k)
        self.app = self.exe.parents[2]
        self.new = self.data / "update.zip"
        self.fresh, self.old = (self.app.with_name(f".{self.app.stem} {what}.app") for what in ("new", "old"))
        self.rule = self.signer(self.app)
        # opened straight from Downloads, macOS runs a hidden copy that can't be changed
        self.can = "/AppTranslocation/" not in str(self.app) and os.access(self.app.parent, os.W_OK) and os.access(self.app, os.W_OK)
        self.auto = self.can and bool(self.rule)

    @staticmethod
    def _run(*cmd, wait=120):
        try:
            r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace", timeout=wait)
            return r.returncode == 0, r.stdout + r.stderr
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)

    def signer(self, app):
        """What macOS recognises this app by, or "" if that changes with every version."""
        m = re.search(r"^designated => (.*)$", self._run("codesign", "-d", "-r-", app)[1], re.M)
        return m[1].strip() if m and "certificate" in m[1] else ""

    def tidy(self):
        self.new.unlink(missing_ok=True)
        for left in (self.old, self.fresh):
            shutil.rmtree(left, ignore_errors=True)

    def _test(self, file):
        """Unpack it, check it's whole and signed by the same people, and that it runs."""
        good, out = self._run("ditto", "-x", "-k", file, self.data / "update")
        try:
            app = self.data / "update" / "Ticket checker.app"
            good = good and app.exists() and self._run("codesign", "--verify", "--deep", "--strict", app)[0]
            if good and self.rule and not self._run("codesign", "--verify", f"-R={self.rule}", app)[0]:
                self.log("the update is signed by someone else")
                good = False
            if not good or not super()._test(app / "Contents/MacOS" / self.exe.name):
                return False
            good, out = self._run("ditto", app, self.fresh)
            return good
        finally:
            shutil.rmtree(self.data / "update", ignore_errors=True)
            if not good:
                self.log(out[-300:])

    def swap(self):
        self.app.rename(self.old)
        try:
            self.fresh.rename(self.app)
        except OSError:
            self.old.rename(self.app)
            raise
        self.new.unlink(missing_ok=True)
        if not self.rule:                               # it'll have to ask again, and an old entry would get in the way
            for what in ("ScreenCapture", "Accessibility", "ListenEvent"):
                self._run("tccutil", "reset", what, self.ID, wait=10)


class Updater:
    auto = can = True

    def __init__(self, folder=HERE, python=None):
        self.folder = Path(folder)
        exe = Path(python or sys.executable)
        self.python = str(exe.with_name("python.exe") if exe.name.lower() == "pythonw.exe" else exe)
        self.skip = self.folder / "update_skipped.txt"      # a version that didn't work: wait for the next one

    def run(self, *cmd, wait=20):
        """(worked, output)"""
        try:
            r = subprocess.run(cmd, cwd=self.folder, env=QUIET, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=wait, stdin=subprocess.DEVNULL, creationflags=HIDE)
            return r.returncode == 0, (r.stdout + r.stderr).strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)

    def git(self, *args, wait=20):
        return self.run("git", *args, wait=wait)

    def log(self, text):
        write_log(self.folder, text)

    def version(self):
        good, out = self.git("log", "-1", "--format=%cd (%h)", "--date=format:%d %b %Y %H:%M")
        return out if good else "not from git"

    def look(self):
        """(the newer version's id or "", what to tell you)"""
        if not (self.folder / ".git").exists():
            return "", "Not set up for updates"
        if not self.git("fetch", "--quiet", wait=12)[0]:
            return "", "Couldn't reach GitHub"
        good, new = self.git("rev-parse", "@{u}")
        here, now = self.git("rev-parse", "HEAD")
        if not (good and here):
            return "", "Not set up for updates"
        if new == now or self.git("merge-base", "--is-ancestor", new, now)[0]:
            return "", "Up to date"
        if not self.git("merge-base", "--is-ancestor", now, new)[0]:
            return "", "Has changes of its own, so it wasn't updated"
        if self.git("status", "--porcelain", "--untracked-files=no") != (True, ""):
            return "", "Files here were edited, so it wasn't updated"
        try:
            if self.skip.read_text().strip() == new:
                return "", "The latest version didn't work, waiting for the next"
        except OSError:
            pass
        return new, "Update ready"

    def apply(self, asked=False):
        """Move to the newest version, or stay on this one if it doesn't work. True if it changed."""
        new, said = self.look()
        if not new:
            if said != "Up to date":
                self.log(said)
            return False
        old = self.git("rev-parse", "HEAD")[1]
        needs = not self.git("diff", "--quiet", old, new, "--", NEEDS)[0]
        good, out = self.git("merge", "--ff-only", "--quiet", new)
        if good and needs:
            good, out = self.pip()
        if good:
            good, out = self.run(self.python, "-c", "import overlay", wait=40)
        if good:
            self.log(f"updated to {self.version()}")
            return True
        self.log(f"update {new[:7]} didn't work, kept the old version: {out[-600:]}")
        if self.git("rev-parse", "HEAD")[1] == new:
            self.skip.write_text(new)
            self.git("reset", "--keep", old)                # --keep never throws away edits
            if needs:
                self.pip()
        return False

    def pip(self):
        return self.run(self.python, "-m", "pip", "install", "--quiet", "-r", NEEDS, wait=300)


class Checker(threading.Thread):
    """Looks for updates now and then. Restarts only when Roblox has been closed for a while."""

    def __init__(self, stop, on, playing, restart, updater=None, every=300, idle=60):
        super().__init__(daemon=True)
        self.stop, self.on, self.playing, self.restart = stop, on, playing, restart
        self.now = restart                          # for when you ask for it yourself
        self.updater, self.every, self.idle = updater or updates(), every, idle
        self.ready, self.said, self.version, self.asked = "", "", "", threading.Event()

    def run(self):
        self.version = self.updater.version()
        checked, played = time.monotonic(), time.monotonic()    # it was checked as it started
        while not self.stop.is_set():
            now = time.monotonic()
            if self.playing():
                played = now
            if self.asked.is_set() or self.on() and now - checked > self.every:
                self.said = "Checking..."
                self.ready, self.said = self.updater.look()
                checked = time.monotonic()
                self.asked.clear()
            if self.ready and self.updater.auto and self.on() and now - played > self.idle:
                self.restart()
                return
            self.stop.wait(1)


def updates():
    return Updater() if not EXE else MacRelease() if MAC else Release()


def setting():
    """Whether automatic updates are on, without loading the rest of the program."""
    try:
        return json.loads((DATA / "settings.json").read_text(encoding="utf-8")).get("updates", True) is not False
    except (OSError, ValueError, AttributeError):
        return True

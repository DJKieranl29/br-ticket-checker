"""Keeps the checker up to date from GitHub.

Updates go in when the program starts, before anything else is loaded. While it runs it only looks,
and restarts itself once Roblox has been closed, or when you press Update now.
"""
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEEDS = "requirements.txt"
QUIET = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "PYTHONUTF8": "1"}


class Updater:
    def __init__(self, folder=HERE, python=None):
        self.folder = Path(folder)
        exe = Path(python or sys.executable)
        self.python = str(exe.with_name("python.exe") if exe.name.lower() == "pythonw.exe" else exe)
        self.skip = self.folder / "update_skipped.txt"      # a version that didn't work: wait for the next one

    def run(self, *cmd, wait=20):
        """(worked, output)"""
        try:
            r = subprocess.run(cmd, cwd=self.folder, env=QUIET, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=wait, stdin=subprocess.DEVNULL, creationflags=0x08000000)
            return r.returncode == 0, (r.stdout + r.stderr).strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)

    def git(self, *args, wait=20):
        return self.run("git", *args, wait=wait)

    def log(self, text):
        try:
            with open(self.folder / "updates.log", "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%d %b %H:%M:%S}  {text}\n")
        except OSError:
            pass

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

    def apply(self):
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

    def __init__(self, stop, on, playing, restart, updater=None, every=900, idle=60):
        super().__init__(daemon=True)
        self.stop, self.on, self.playing, self.restart = stop, on, playing, restart
        self.updater, self.every, self.idle = updater or Updater(), every, idle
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
            if self.ready and self.on() and now - played > self.idle:
                self.restart()
                return
            self.stop.wait(1)


def setting():
    """Whether automatic updates are on, without loading the rest of the program."""
    from json import loads
    try:
        return loads((HERE / "settings.json").read_text(encoding="utf-8")).get("updates", True) is not False
    except (OSError, ValueError, AttributeError):
        return True

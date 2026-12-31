"""Settings and past journeys, kept as small JSON files beside the program."""
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

from paths import DATA as HERE


def load(path, default):
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
        return got if isinstance(got, type(default)) else default
    except (OSError, ValueError):
        return default


def save(path, data):
    """Written beside it first, so a crash can't leave half a file."""
    part = path.with_suffix(".part")
    try:
        part.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        pass                                        # briefly locked: the next save includes it


class Settings:
    DEFAULTS = {"sound_valid": True, "sound_invalid": True, "boxes": True, "arrow": True, "pulse": True,
                "colour": "Purple", "advice": True, "back": 30, "place": "Bottom right", "keys": True, "hint": True,
                "guard": True, "sound_alarm": True, "updates": True, "summary": True, "scroll": True,
                "mode": "Guard", "driver_near": .4, "driver_pass": True, "driver_platform": True, "driver_time": True, "driver_then": True,
                "driver_sound": True, "driver_tune": "", "driver_place": "By the next stop", "driver_size": "Normal", "driver_switch": True, "sell": False,
                "taught_guard": False, "taught_driver": False,   # which tutorials have been seen
                "shortcuts": False,                              # whether it has asked about shortcuts yet
                "table": [], "names": {}, "areas": {}}          # where the timetable is and what stations are called, if corrected
    COLOURS = {"Purple": "#a020ff", "Pink": "#ff2bd6", "Cyan": "#00d5ff", "Lime": "#8dff00"}
    PLACES = ("Bottom right", "Top right")
    BACK = (15, 20, 30, 45, 60)
    MODES = ("Guard", "Driver")
    NEAR = (.2, .3, .4, .5, .75, 1.0)                    # miles
    SIDES = ("By the next stop", "Top right", "Top left", "Left")
    SIZES = {"Small": .85, "Normal": 1.0, "Large": 1.25}

    def __init__(self, path=HERE / "settings.json"):
        self.path, self.data = path, dict(self.DEFAULTS)
        for k, v in load(path, {}).items():
            if k in self.data and type(v) is type(self.data[k]):
                self.data[k] = v
        if self.data["colour"] not in self.COLOURS:
            self.data["colour"] = "Purple"
        if self.data["place"] not in self.PLACES:
            self.data["place"] = self.PLACES[0]
        for key, these in (("mode", self.MODES), ("driver_near", self.NEAR), ("driver_place", self.SIDES), ("driver_size", self.SIZES)):
            if self.data[key] not in these:
                self.data[key] = self.DEFAULTS[key]
        at = self.data["table"]
        if at and not (len(at) == 3 and all(type(v) in (int, float) and -1 < v < 5 for v in at) and .05 < at[1] - at[0] < 1):
            self.data["table"] = []
        self.data["areas"] = {k: v for k, v in self.data["areas"].items() if isinstance(v, list) and len(v) == 4
                              and all(type(n) in (int, float) and -9 < n < 9 for n in v) and v[2] > .01 and v[3] > .01}
        self.data["names"] = {k: v for k, v in self.data["names"].items() if v and isinstance(v, str)}

    def __getitem__(self, k):
        return self.data[k]

    def set(self, k, v):
        self.data[k] = v
        save(self.path, self.data)


def passengers(j):
    """How many people you checked on a journey, whatever the result."""
    return j["valid"] + j["invalid"] + j.get("check", 0)


class Journeys:
    """One entry per train: its stops with timings, and the tickets checked on it."""
    KEEP = 200
    LEAP = 2000                                         # nothing pays this much at once, so it's a misreading

    def __init__(self, path=HERE / "journeys.json", clock=datetime.now):
        self.path, self.clock, self.lock = path, clock, threading.RLock()
        self.all, self.open, self.last = load(path, []), None, None
        self.points = self.before = None                # your points now, and before they last changed
        self.done = None                                # the journey that's just ended, for the summary
        self.earned = self.gain = 0                     # since the program opened, and at the last change

    def current(self, train=""):
        with self.lock:
            now = self.clock()
            if self.open is None and self.all:
                # carry on with the same train if the program was only restarted
                j = self.all[-1]
                if not j.get("ended") and now - datetime.fromisoformat(j["seen"]) < timedelta(minutes=20) \
                        and (not train or not j["train"] or j["train"] == train):
                    self.open = j
            if self.open is None:
                self.open = {"started": now.isoformat(timespec="seconds"), "train": train, "stops": [],
                             "valid": 0, "invalid": 0}
                if self.points is not None:
                    self.open["points"] = 0
                self.all = self.all[-self.KEEP + 1:] + [self.open]
            self.open["train"] = self.open["train"] or train
            self.open["seen"] = now.isoformat(timespec="seconds")
            return self.open

    def complete(self):
        """Worked to the end of the route. Once for each journey, and not for one you only just joined."""
        with self.lock:
            j = self.open
            if j and not j.get("summed") and len(j["stops"]) > 1:
                j["summed"] = True
                self.done = j
                self._write()

    def finish(self):
        with self.lock:
            if self.open:
                self.complete()
                self.open["ended"] = True
                self._write()
            self.open = self.last = None

    @staticmethod
    def _route(j, route):
        """Where the train started and is going. The first reading stays: the timetable changes when it turns round."""
        for key, name in zip(("from", "to"), route):
            if name and not j.get(key):
                j[key] = name

    def arrived(self, train, name, run, route=()):
        with self.lock:
            j = self.current(train)
            self._route(j, route)
            j["stops"].append({"name": name or "Unknown stop", "at": f"{self.clock():%H:%M}",
                               "run": run and round(run), "guarding": None})
            self._write()

    def left(self, train, name, guarding, route=()):
        with self.lock:
            j = self.current(train)
            self._route(j, route)
            if not j["stops"] or j["stops"][-1]["name"] != (name or "Unknown stop"):
                self.arrived(train, name, None)
            j["stops"][-1]["guarding"] = guarding and round(guarding)
            self._write()

    def ticket(self, train, verdict, fix=False):
        """Count a result. `fix` replaces the last one: its Fourthcard turned up late."""
        with self.lock:
            j, key = self.current(train), verdict.lower()
            if fix and self.last and j[self.last]:
                j[self.last] -= 1
            j[key] = j.get(key, 0) + 1
            self.last = key
            self._write()

    def score(self, n):
        """Your points as the game shows them. What you gain goes to this journey; spending isn't taken off."""
        with self.lock:
            if n == self.points:
                return
            if self.points is None:
                gain = 0
            elif n == self.before:
                gain = -self.gain                       # back to what it was: the last reading was wrong
            else:
                gain = n - self.points if 0 < n - self.points <= self.LEAP else 0
            self.before, self.points, self.gain = self.points, n, gain
            self.earned += gain
            j = self.open
            if j is None and self.all and self.clock() - datetime.fromisoformat(self.all[-1]["seen"]) < timedelta(minutes=5):
                j = self.all[-1]                        # paid just after the journey ended
            if j is not None:
                j["points"] = max(0, j.get("points", 0) + gain)
                self._write()

    def _write(self):
        save(self.path, self.all)


class Tickets:
    """Every ticket checked: what was read, the result, a picture, and whether you marked it wrong."""
    KEEP = 500
    WRONG = ("Should be valid", "Should be invalid", "Something else")

    def __init__(self, path=HERE / "tickets.json", folder=HERE / "tickets", clock=datetime.now):
        self.path, self.folder, self.clock, self.lock = path, folder, clock, threading.RLock()
        self.all, self.version = load(path, []), 0
        self.later = ThreadPoolExecutor(1)              # saving a picture mustn't hold up a check

    def get(self, tid):
        with self.lock:
            return next((t for t in reversed(self.all) if t["id"] == tid), None)

    def put(self, tid, entry, img):
        """Add a ticket, or update it if it is the one already open. Returns its id."""
        with self.lock:
            old = self.get(tid) if tid else None
            if old is None:
                now = self.clock()
                tid, n = f"{now:%Y%m%d-%H%M%S}", 1
                while self.get(tid):
                    n += 1
                    tid = f"{now:%Y%m%d-%H%M%S}-{n}"
                old = {"id": tid, "at": now.isoformat(timespec="seconds"), "wrong": "", "note": "", "history": []}
                self.all.append(old)
            old["history"].append(entry["verdict"])     # CHECK first, then VALID, for instance
            old.update(entry, shot=f"{tid}.webp")
            self._trim()
            self._write()
        self.later.submit(self._picture, tid, img)
        return tid

    def mark(self, tid, wrong=None, note=None):
        with self.lock:
            t = self.get(tid)
            if t:
                if wrong is not None:
                    t["wrong"] = wrong
                if note is not None:
                    t["note"] = note
                self._write()

    def judged(self, tid, title, why):
        """The game said this ticket was wrongly accepted or rejected."""
        with self.lock:
            t = self.get(tid)
            if t:
                t["game"] = {"title": title, "why": why}
                right = "INVALID" if "accept" in title.lower() else "VALID" if "reject" in title.lower() else ""
                if right and t["verdict"] in ("VALID", "INVALID") and t["verdict"] != right and not t["wrong"]:
                    t["wrong"] = f"Should be {right.lower()}"       # so it was this checker that got it wrong
                self._write()

    def told(self, since):
        """How many times the game has told you off since then."""
        with self.lock:
            return sum(bool(t.get("game")) and t["at"] >= since for t in self.all)

    def _picture(self, tid, img):
        try:
            self.folder.mkdir(exist_ok=True)
            img.save(self.folder / f"{tid}.webp", quality=90, method=2)
        except OSError:
            pass

    def _trim(self):
        """Drop the oldest beyond KEEP, but never a mistake, yours or ours."""
        extra = len(self.all) - self.KEEP
        for t in [t for t in self.all if not (t["wrong"] or t.get("game"))][:max(0, extra)]:
            self.all.remove(t)
            try:
                (self.folder / t["shot"]).unlink()
            except OSError:
                pass

    def _write(self):
        self.version += 1
        save(self.path, self.all)

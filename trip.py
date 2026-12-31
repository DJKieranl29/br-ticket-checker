"""Times each run between stations and each guarding procedure, and says when to check tickets.

Guarding starts at the first door prompt on arrival and ends when the train pulls away.
A run is the time from pulling away to the next station's first door prompt.
"""
import re
import statistics
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import ImageOps
from rapidfuzz import fuzz

import checker as c
from stations import stations
import lens
from paths import DATA as HERE
from store import load, save

SHORT = 75          # a run shorter than this isn't worth starting checks on
GUARDING = 50       # until we've timed some
ENDED = 20          # seconds guarding at the last stop before the summary comes up
OPENING, OPEN, CLOSING, LEAVING, OTHER = "opening", "open", "closing", "leaving", "other"
CUES = ((LEAVING, ("cleared the station", "wait until train has")), (OPEN, ("doors open",)),
        (OPENING, ("unlock doors", "open local")), (CLOSING, ("close doors", "doors closing")))


def cue(text):
    """Which step of the guarding procedure the message at the top is about, or None."""
    t = c.look(text.replace("@", "oo"))                 # "Doors" often comes out as "D@rs"
    if len(t) < 4:
        return None
    return next((kind for kind, says in CUES if len(t) > 6 and not (kind == CLOSING and c.look("local") in t) and any(
        fuzz.partial_ratio(c.look(s), t) >= 84 for s in says)), OTHER)


MESSAGES = ("Watch for hazards. Wait until train has cleared the station.", "Doors open", "Close Doors", "Unlock Doors",
            "Open Local Door", "Doors open. Waiting for driver to choose a route.", "Doors Closing. Wait for doors to close.",
            "Local Door Closing. Wait for local door to close.", "Wait for Driver. Driver is unlocking doors.",
            "Open guard panel. Find a panel near a door and unlock it.", "Unlock guard panel", "Buzz the driver", "Signal Bell",
            "The train you were guarding despawned.")


def proper(text):
    """The message as the game words it, when what was read is only a letter or two out."""
    said = re.sub(r"^\w (?=\w)", "", text)               # the key to press, in front
    best = max(MESSAGES, key=lambda m: fuzz.ratio(c.look(m), c.look(said)))
    return best if fuzz.ratio(c.look(best), c.look(said)) >= 86 and cue(best) == cue(text) else text


def slip(text):
    """True for the game's note that a ticket was wrongly accepted or rejected: it isn't guarding."""
    t = c.look(text)
    return len(t) > 8 and any(fuzz.partial_ratio(c.look(s), t) >= 82 for s in (
        "Ticket Falsely", "Falsely Accepted", "Falsely Rejected", "invalid for the following", "valid for the following reason"))


def reasons(text):
    """(title, [reasons]) from that note."""
    m = re.search(r"(?i)^(.*?falsely\s+\w+)", text)
    title = m[1].strip() if m else "Ticket Falsely Judged"
    title = title[title.lower().find("ticket"):] if "ticket" in title.lower() else title
    _, found, rest = text.partition(next(iter(re.findall(r"(?i)reasons?\s*[:;.]?", text)), "\0"))
    return title, [r.strip(" .-") for r in re.split(r"(?:^|\s)[-\u2013\u2014\u2022]\s*", rest) if len(c.norm(r)) > 3] if found else []


def waiting(text):
    """True for the message shown at the start of a route until the driver sets off."""
    return fuzz.partial_ratio(c.look("waiting for driver"), c.look(text)) >= 80


def points(pic):
    """The number in a picture of the points counter, or None."""
    lines = c.ocr(ImageOps.expand(ImageOps.autocontrast(ImageOps.grayscale(pic)), 12, 20), scale=3, invert=True)
    said = re.sub(r"[\s,.]", "", lines[0][2]) if len(lines) == 1 else ""
    return int(said) if re.fullmatch(r"[0-9]{1,8}", said) else None


def clock(seconds):
    s = max(0, int(round(seconds)))
    return f"{s // 60}:{s % 60:02d}"


class Times:
    """The last ten timings of every run and every station's guarding, kept in timings.json."""

    def __init__(self, path=HERE / "timings.json"):
        self.path = path
        self.data = load(path, {})
        self.data.setdefault("runs", {})
        self.data.setdefault("guarding", {})
        self._tidy()

    def _tidy(self):
        """Put right the names kept from before there was a list of stations."""
        right = lambda n: stations.find([n])[0] or n
        for kind in ("runs", "guarding"):
            out = {}
            for key, v in self.data[kind].items():
                key = " > ".join(right(n) for n in key.split(" > "))
                out[key] = (out.get(key, []) + v)[-10:]
            self.data[kind] = out

    def _name(self, name):
        """The spelling already on file, as the timetable reads slightly differently each time."""
        if real := stations.name(name):
            return real
        known = {n for key in self.data["runs"] for n in key.split(" > ")} | set(self.data["guarding"])
        return name if name in known else next((n for n in sorted(known) if c.same(name, n, 90)), name)

    def run_key(self, a, b):
        return f"{self._name(a)} > {self._name(b)}"

    def add(self, kind, key, seconds):
        self.data[kind][key] = (self.data[kind].get(key, []) + [round(seconds)])[-10:]
        save(self.path, self.data)

    def guarding(self, name=None):
        own = self.data["guarding"].get(self._name(name)) if name else None
        every = own or [s for v in self.data["guarding"].values() for s in v]
        return statistics.median(every) if every else GUARDING

    def run(self, a, b):
        v = self.data["runs"].get(self.run_key(a, b))
        return statistics.median(v) if v else None


class Trip:
    """Follows the train from the messages at the top of the screen. `now` is in seconds."""

    def __init__(self, times, log=lambda s: None, journeys=None, back=lambda: 30):
        self.times, self.log, self.journeys, self.back = times, log, journeys, back
        self.forget()

    def forget(self):
        self.state = None                   # None, "station" or "running"
        self.at = None                      # timetable minute of the stop we're at, or last left
        self.since = self.pending = self.cue_at = self.looked = None
        self.minute = 0
        self.cleared = None                 # when the train was last seen pulling away
        self.free = False                   # waiting to set off, so tickets can be checked
        self.exact, self.pending_exact, self.delay, self.last_run = False, False, 0, None

    # ----- which stop is it -----
    @staticmethod
    def _gap(a, b):
        """Minutes from b to a, the short way round midnight."""
        return (a - b + 720) % 1440 - 720

    def _next(self, sched, at):
        ts = sched._times()
        i = ts.index(at) + 1 if at in ts else len(ts)
        return ts[i] if i < len(ts) and (at, ts[i]) in sched.links else None

    def _place(self, sched, minute):
        """The stop we're at: the next one if the time fits, else whichever is due about now."""
        due = minute - self.delay
        after = self._next(sched, self.at) if self.state == "running" else None
        if sched.current is not None and (self.state != "running" or self._ahead(sched, self.at, sched.current)):
            return sched.current
        if after is not None and abs(self._gap(after, due)) <= 3:
            return after
        near = min(sched.rows, key=lambda t: abs(self._gap(t, minute)), default=None)
        return near if near is not None and abs(self._gap(near, minute)) <= 4 else None

    @staticmethod
    def _ahead(sched, a, b):
        """True if stop b comes after stop a, or a isn't on this timetable."""
        ts = sched._times()
        return b in ts and (a not in ts or ts.index(b) > ts.index(a))

    def _catch_up(self, sched, now, minute):
        """Put right a stop we missed: the timetable crosses each one out as the train leaves it."""
        ts, cur = sched._times(), sched.current
        if self.state != "running" or self.at not in ts or cur not in ts[1:]:
            return
        left = ts[ts.index(cur) - 1]
        if not self._ahead(sched, self.at, left):
            return
        self.log(f"missed    {self.name(sched, left)}, but it's crossed out")
        self.at, self.exact, self.pending = left, False, None
        self.since = self.cleared if self.cleared and self.cleared > self.since else now
        self.delay = self._gap(minute - (now - self.since) / 60, left)
        if self.journeys:
            self.journeys.arrived(sched.train, self.name(sched, left), None, self.route(sched))
            self.journeys.left(sched.train, self.name(sched, left), None, self.route(sched))

    @staticmethod
    def name(sched, t):
        return sched.rows[t].name if t in sched.rows else ""

    def route(self, sched):
        """(first stop, last stop) of the timetable, each blank until that end of the list has been seen."""
        ts = sched._times()
        return (self.name(sched, ts[0]) if ts and sched.top else "", self.name(sched, ts[-1]) if ts and sched.bottom else "")

    # ----- what just happened -----
    def see(self, kind, sched, now, minute):
        """Tell it which message is showing (or None), about twice a second."""
        # If we weren't looking just before, it may have started earlier than this.
        sharp = self.looked is not None and now - self.looked < 3
        self.looked, self.minute = now, minute
        if kind:
            self.cue_at = now
        if kind in (OPENING, OPEN, CLOSING, OTHER) and self.state != "station" and not (
                self.state == "running" and now - self.since < 20):
            if self.pending is None:
                self.pending, self.pending_exact = now, sharp
            if kind in (OPEN, CLOSING):     # the prompts can show at any door, so wait for these
                self._arrive(sched, minute)
        elif self.pending is not None and self.state != "station" and now - (self.cue_at or 0) > 15:
            self.pending = None
        if kind == LEAVING:
            if self.cleared is None or now - self.cleared > 60:
                self.cleared = now
            if self.state != "running":
                self._leave(sched, now, minute, sharp)
        self._catch_up(sched, now, minute)
        if self.state == "station" and self.at is None and sched.current is not None:
            self.at = sched.current         # the timetable was read after we arrived
        elif self.state == "station" and self.at not in sched.rows and sched.current in sched.rows and sched.complete:
            # the train has turned round: same train, new timetable, and we're at its first stop
            if self.journeys:
                self.journeys.finish()
            self.at, self.since, self.exact, self.last_run, self.delay = sched.current, now, False, None, 0
            if self.journeys:
                self.journeys.arrived(sched.train, self.name(sched, self.at), None, self.route(sched))
        if self.journeys and self.state == "station" and sched.bottom and self.at in sched.rows and self.at == sched._times()[-1] \
                and not self._first(sched) and now - self.since >= ENDED:
            self.journeys.complete()        # the end of the route
        if self.state == "station" and now - self.since > 5400 or self.state == "running" and now - self.since > 1800:
            self.forget()

    def _arrive(self, sched, minute):
        before, was, start = self.at, self.state, self.pending
        here = self._place(sched, minute)
        self.last_run = None
        if was == "running" and here is not None and here == self._next(sched, before):
            self.last_run = start - self.since
            if self.exact and self.pending_exact:
                a, b = self.name(sched, before), self.name(sched, here)
                self.times.add("runs", self.times.run_key(a, b), self.last_run)
                self.log(f"run       {a} > {b}: {clock(self.last_run)}")
        self.state, self.at, self.since, self.exact, self.pending = "station", here, start, self.pending_exact, None
        if here is not None:
            self.delay = self._gap(minute, here)
        if self.journeys:
            self.journeys.arrived(sched.train, self.name(sched, here), self.last_run, self.route(sched))

    def _first(self, sched):
        """True at the start of the route, where the train waits for its departure time."""
        return sched.top and self.at in sched.rows and self.at == sched._times()[0]

    def loading(self, kind, sched):
        """True while the doors stand open at the first stop with time to spare: tickets are fine then."""
        return kind == OPEN and self.state == "station" and self._first(sched) \
            and self._gap(self.at, self.minute) * 60 > self.back()

    def _leave(self, sched, now, minute, sharp):
        spent = now - self.since if self.state == "station" and self.exact and sharp else None
        first = self._first(sched)
        if self.state != "station":
            ts, cur = sched._times(), sched.current     # the big dot has already moved on to the next stop
            self.at = ts[ts.index(cur) - 1] if cur in ts[1:] else self._place(sched, minute)
        elif first:
            spent = None                                # waiting for the off isn't a normal guarding time
        elif self.exact and sharp and self.at is not None:
            name = self.name(sched, self.at)
            self.times.add("guarding", self.times._name(name), now - self.since)
            self.log(f"guarding  {name}: {clock(now - self.since)}")
        if self.at is not None:
            self.delay = self._gap(minute, self.at)
        if self.journeys:
            self.journeys.left(sched.train, self.name(sched, self.at), spent, self.route(sched))
        self.state, self.since, self.exact, self.pending = "running", now, sharp, None

    # ----- what to say -----
    def expect(self, sched, a, b):
        """(seconds the run should take, whether we've really timed it)"""
        timed = self.times.run(self.name(sched, a), self.name(sched, b))
        if timed is not None:
            return timed, True
        return max(20, self._gap(b, a) * 60 - self.times.guarding(self.name(sched, b))), False

    def advice(self, sched, now):
        """(headline, detail, urgent, how far through the run 0-1) or None when we don't know where we are."""
        if self.state is None or self.at not in sched.rows:
            return None
        after, spent = self._next(sched, self.at), now - self.since
        if self.state == "station":
            if self._first(sched):
                wait = self._gap(self.at, self.minute) * 60
                due = f"Leaves {self.name(sched, self.at)} at {self.at // 60:02d}:{self.at % 60:02d}, " + (
                    f"in {clock(wait)}." if wait > 0 else "any moment.")
                showing = self.cue_at is not None and self.cue_at == self.looked
                if (self.free or not showing) and wait > self.back():
                    return "Check tickets now", due, False, None
                return "Waiting to depart", due + (" Still guarding." if showing and not self.free else ""), False, None
            title = f"{self.name(sched, self.at)}: guarding {clock(spent)}"
            took = f"Run here took {clock(self.last_run)}. " if self.last_run is not None else ""
            if after is None:
                return title, took.strip(), False, None
            run, timed = self.expect(sched, self.at, after)
            tip = "too short for checks" if run < SHORT else "good for checks"
            detail = f"{took}Next run {'' if timed else 'about '}{clock(run)}, {tip}."
            best = self.best(sched) if run < SHORT else None
            return title, detail + (f" Best: {best}." if best else ""), False, None
        if after is None:
            return None
        run, timed = self.expect(sched, self.at, after)
        left, about, to, back = run - spent, "" if timed else "about ", self.name(sched, after), self.back()
        part = min(1, spent / run)
        if left <= back or run < SHORT:
            return "Be at the doors", f"{to} in {about}{clock(left)}" if left > 0 else f"{to} any moment", True, part
        return "Check tickets now", f"{about.capitalize()}{clock(left - back)} left before {to}", False, part

    def best(self, sched):
        """The longest run still to come, once there's more than one to choose from."""
        ts = sched._times()
        if self.at not in ts:
            return None
        ahead = [(self.expect(sched, a, b)[0], a, b) for a, b in zip(ts, ts[1:])
                 if (a, b) in sched.links and ts.index(a) >= ts.index(self.at) + (self.state == "running")]
        if len(ahead) < 2:
            return None
        run, a, b = max(ahead, key=lambda x: x[0])
        return f"{self.name(sched, a)} to {self.name(sched, b)}, {clock(run)}"


class Watch(threading.Thread):
    """Reads the message at the top of the game about twice a second."""

    def __init__(self, table, stop, grabber, game_box, note, times=None, journeys=None, back=lambda: 30):
        super().__init__(daemon=True)
        self.table, self.stop, self.grabber, self.game_box, self.note = table, stop, grabber, game_box, note
        self.trip = Trip(times or Times(), self._keep, journeys, back)
        self.line, self.said, self.train = None, "", None
        self.guarding = ""                              # the message showing, while there is one
        self.streak = 0
        self.blocking = ""                              # the same, but only when tickets mustn't be checked
        self.waited = 0.0
        self.judged = lambda title, why, new: None      # told when the game says a ticket was judged wrongly
        self.scored, self.score = 0.0, None             # when the points were last read, and what they said
        self.slipped, self.told = 0.0, None             # when that note was last showing, and what it said

    @staticmethod
    def _keep(text):
        with open(HERE / "trips.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%d %b %H:%M:%S}  {text}\n")

    @staticmethod
    def where(W, H):
        k = H / 1080
        return int(W / 2 - 87 * k), int(30 * k), int(W / 2 + 87 * k), int(100 * k)

    @staticmethod
    def panel(grab, box):
        """How far down the guard panel reaches, or 0. On some trains it's at the top, pushing the message lower."""
        W, H = box[2] - box[0], box[3] - box[1]
        k, half = H / 1080, int(330 * H / 1080)
        top = int(76 * k)
        a = np.asarray(grab((box[0] + W // 2 - half, box[1] + top, box[0] + W // 2 + half, box[1] + int(420 * k)))).astype(int)[..., :3]
        band = a[:max(3, int(10 * k))]                  # above its buttons it's one flat grey, right across
        mid = np.median(band[:, half - 9:half + 9], (0, 1))
        if not 25 < mid.mean() < 170 or np.ptp(mid) > 10:
            return 0
        same = (abs(band - mid).max(2) < 9).mean(0) > .8
        l, r = half, half
        while l > 0 and same[l - 1]:
            l -= 1
        while r < len(same) - 1 and same[r + 1]:
            r += 1
        # its edges are in the picture, and as far out on both sides
        if l < 3 or r > len(same) - 4 or r - l < 200 * k or abs(l + r - 2 * half) > 14 * k:
            return 0
        sides = [a[:, int(l + 6 * k)], a[:, int(r - 6 * k)]]
        ends = [int(np.argmax(np.r_[abs(s - mid).max(1) >= 9, True])) for s in sides]
        return top + ends[0] if abs(ends[0] - ends[1]) < 6 * k and 40 * k < ends[0] < len(a) else 0

    @classmethod
    def places(cls, grab, box):
        """Where the message can be: under the guard panel first, if it's showing, then its usual place."""
        W, H = box[2] - box[0], box[3] - box[1]
        l, t, r, b = usual = cls.where(W, H)
        low = cls.panel(grab, box)
        if low:
            low = lens.into("message", W, H, (0, low, 0, low))[1] + int(5 * H / 1080)
        return ([(l, low, r, low + b - t)] if low else []) + [usual]

    @staticmethod
    def score_at(W, H):
        k = H / 1080
        return int(W - 225 * k), int(14 * k), int(W - 129 * k), int(54 * k)

    def _points(self, grab, box, now):
        """Read the points counter, top right, every couple of seconds. Two readings must agree."""
        if not self.trip.journeys or now - self.scored < 2:
            return
        self.scored = now
        n = points(lens.see(grab, box, "points", self.score_at(box[2] - box[0], box[3] - box[1])))
        if n is not None and n == self.score:
            self.trip.journeys.score(n)
        self.score = n

    def _slip(self, grab, box, now, top):
        """Read the whole note, reasons and all, and pass it on. It can take a moment to slide in."""
        new = now - self.slipped > 1.5
        self.slipped = now
        if new:
            self.told = None
        w, k = box[2] - box[0], (box[3] - box[1]) / 1080
        pic = lens.see(grab, box, "message", (int(w / 2 - 87 * k), top, int(w / 2 + 87 * k), top + int(200 * k)))
        lines = c.ocr(ImageOps.expand(ImageOps.grayscale(pic), 12, 40), scale=2, invert=True)
        said = reasons(" ".join(l[2] for l in lines))
        if self.told is None or len("".join(said[1])) > len("".join(self.told[1])):
            self._keep(f"game says {said[0]}: {', '.join(said[1]) or '?'}")
            self.judged(*said, self.told is None)
            self.told = said

    @staticmethod
    def read(pic):
        """The message's text. It is always centred, which text out in the world isn't."""
        lines = c.ocr(ImageOps.expand(ImageOps.grayscale(pic), 12, 40), scale=2, invert=True)
        return " ".join(l[2] for l in lines if len(c.norm(l[2])) > 3
                        and abs((l[3][0] + l[3][2]) / 2 - 12 - pic.width / 2) < pic.width * .16)

    def run(self):
        grab, last, text = self.grabber(), None, ""
        while not self.stop.is_set():
            try:
                box = self.game_box()
                if box:
                    at = self.places(grab, box)[0]
                    pic = lens.see(grab, box, "message", at)
                    # Compare shades, not brightness: an open ticket dims the message too.
                    grey = np.asarray(pic.convert("L")).astype(int)
                    if last is None or last.shape != grey.shape or (abs(grey - last) > 20).sum() > 20:
                        last = grey
                        text = self.read(pic) if np.ptp(grey) > 40 else ""
                    sched, now, clk = self.table.now, time.perf_counter(), datetime.now()
                    if self.train and sched.train and not c.same(sched.train, self.train, 75):
                        self.trip.forget()
                        if self.trip.journeys:
                            self.trip.journeys.finish()
                    self.train = sched.train or self.train
                    if slip(text):
                        self._slip(grab, box, now, at[1])
                    # the note fading in or out can be misread, so ignore what isn't clearly a step
                    fading = now - self.slipped < 1.5 and cue(text) == OTHER
                    kind = None if slip(text) or fading else cue(text)
                    if kind and text != self.said:
                        self.said = text
                        self._keep(f"saw       {text}")
                    # two looks in a row to change its mind, so a flicker can't set off the alarm
                    self.streak = self.streak + 1 if bool(kind) != bool(self.guarding) else 0
                    if self.streak >= 2 or kind and self.guarding:
                        self.guarding, self.streak = proper(text) if kind else "", 0
                    self.trip.see(kind, sched, now, clk.hour * 60 + clk.minute + clk.second / 60)
                    # Waiting for the driver at the first station is fine for tickets. It has to be gone for
                    # over a second to end, so one misread can't set off the alarm.
                    if kind and waiting(text) and self.trip.state == "station" and self.trip._first(sched) \
                            or self.trip.loading(kind, sched):
                        self.waited = now
                    self.trip.free = bool(self.guarding) and self.trip.state == "station" and 0 < now - self.waited < 1.2 \
                        or bool(kind) and self.waited == now
                    self.blocking = "" if self.trip.free else self.guarding
                    self.line = self.trip.advice(sched, now)
                    if self.guarding and (self.line is None or self.trip.state != "station"):
                        self.line = "Guarding", self.guarding, True, None
                    self._points(grab, box, now)
                else:
                    self.guarding = self.blocking = ""
            except Exception:
                self.note(traceback.format_exc())
            time.sleep(.4)

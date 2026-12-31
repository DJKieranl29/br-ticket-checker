"""Always-on-top ticket verdict for British Railway on Roblox. Run start.bat."""
import copy
import queue
import sys
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import checker as c
import debug
import driver
import keys
import lens
import news
import notice
import panel
import sell
import shortcut
import system
import trip
import tutorial
import update
from lens import frame
from paths import DATA, sound
from store import Journeys, Settings, Tickets
from system import Grabber, in_front, roblox_box

settings = Settings()
LOG = DATA / "log.txt"
HINT = 7                                            # seconds on one ticket before a reminder of the keys
SOUNDS = {c.VALID: "valid.wav", c.INVALID: "invalid.wav", c.CHECK: "scan.wav"}


class Eyes:
    """Grabs the screen for the ticket reader, blanking out our ticket machine so its ticket is never read."""

    def __init__(self, grab, table):
        self.grab, self.table = grab, table

    def __call__(self, box):
        img, hide = self.grab(box), self.table.cover
        if hide:
            l, t = max(hide[0], box[0]) - box[0], max(hide[1], box[1]) - box[1]
            r, b = min(hide[2], box[2]) - box[0], min(hide[3], box[3]) - box[1]
            if r > l and b > t:
                img.paste((24, 26, 32), (l, t, r, b))
        return img


def beep(verdict):
    if not settings["sound_valid" if verdict == c.VALID else "sound_invalid"]:
        return
    f = sound(SOUNDS[verdict])
    if f.exists():
        system.play(f)


def note(line):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + line + "\n")


def pointers(why, t, boxes, size, box):
    """Where on the screen to point, for what's wrong."""
    part = "buttons" if why and why[0][0] == "No ticket" else "ticket"
    return [(box[0] + l, box[1] + tp, box[0] + r, box[1] + b)
            for l, tp, r, b in (lens.back(part, *size, s) for s in c.spots(why, t, boxes, size))]


class Timetable(threading.Thread):
    """Reads the schedule in the background, so a ticket never waits for it."""

    def __init__(self, stop, reset):
        super().__init__(daemon=True)
        self.stop, self.reset, self.now, self.version = stop, reset, c.Schedule(), 0
        self.box = None                             # the game, while it can be seen
        self.cover = None                           # where our ticket machine is, if it's open
        self.extra = None                           # the debugger's share of the work
        self.resized = 0                            # goes up when that changes, so an open ticket is read again
        self.window, self.sized, self.sizes, self.measured, self.lost = None, False, None, -99.0, None  # working out how big the game draws things
        self.find, self.missed = False, -99.0       # asked to look for the timetable; when that last failed
        self.busy = False                           # a ticket is being read right now
        self.marks = []                             # what to highlight, as boxes on the screen
        self.watch = None                           # follows the train between stations
        self.journeys = None                        # where results are counted
        self.tickets, self.ticket = None, None      # where tickets are kept, and the one open now
        self.invalid = self.nudge = False           # the open ticket is INVALID; E was pressed on it too soon
        self.recent = []                            # last few tickets: [id, last time its button was up]
        self.alarm = None                           # the button to cover, while a ticket is open mid-guarding

    def _find(self, grab, box):
        time.sleep(.3)                              # let our own writing clear first
        at = c.find_schedule(grab(box))
        if at:
            settings.set("table", c.table_place(box[3] - box[1], at))
            self.reset.set()
        else:
            self.missed = time.monotonic()
        self.find = False

    def _size(self, grab, box):
        """Work out how big the game draws its boxes, once for each size of window."""
        window, place = (box[2] - box[0], box[3] - box[1]), settings["table"]
        if window != self.window:
            c.px = system.scale()
            self.window, self.sized, self.sizes, self.measured, c.ui = window, False, None, -99.0, lens.guess(window[1])
        if self.sized and self.lost and time.monotonic() - self.lost > 10:
            self.sized, self.sizes, self.lost = False, None, None       # can't read it any more: has the size changed?
        if self.sized or self.busy or time.monotonic() - self.measured < 4:
            return False
        z = lens.measure(grab, box, place)
        # two goes must agree before anything changes, so one misread can't upset it
        agree = z is not None and (bool(place) or self.sizes is not None and abs(z - self.sizes) < .02)
        self.sizes, self.measured = z, time.monotonic() if z is None else self.measured
        if not agree:
            return False
        self.sized, was, c.ui = True, c.ui, z
        self.resized += z != was
        if z != 1:
            note(f"the game draws its boxes {z} times the usual size")
        return z != was

    def run(self):
        grab, last = Grabber(), None
        while not self.stop.is_set():
            try:
                box = self.box = roblox_box()
                if box and self.extra:
                    self.extra(grab, box)
                if settings["mode"] == "Driver":        # no timetable to read
                    if box and not self.sized:
                        c.px, c.ui = system.scale(), lens.guess(box[3] - box[1])
                    time.sleep(.4)
                    continue
                if self.find and box:
                    self._find(grab, box)
                if self.reset.is_set():
                    self.reset.clear()
                    self.now, last = c.Schedule(), None
                    self.version += 1
                if box and self._size(grab, box):
                    last = None
                area = c.table_area(box[2] - box[0], box[3] - box[1], settings["table"]) if box else None
                img = frame(grab, box, "schedule", area=area) if box and not self.busy else None
                # white writing only, so the view behind the box doesn't count as a change
                text = np.asarray(img.crop([int(v) for v in (area[0], area[2] - 325 * (area[1] - area[0]) / 201, area[1], area[2])]).convert("L")) > 165 \
                    if img else None
                if img and (last is None or last.shape != text.shape or (last != text).sum() > 25):
                    new = copy.deepcopy(self.now)
                    seen = new.update(img, area)
                    last = text if seen and new.settled else None
                    self.lost = None if seen else self.lost or time.monotonic()
                    if (new.stops, new.complete) != (self.now.stops, self.now.complete):
                        self.version += 1
                    self.now = new
            except Exception:
                note(traceback.format_exc())
            self.reset.wait(.7 if self.now.complete else .25)


def signature(img, boxes):
    return [np.asarray(img.crop(b).convert("L").resize((60, 34))).astype(int) for b in boxes]


def moved(a, b):
    return len(a) != len(b) or any(abs(x - y).max() > 12 for x, y in zip(a, b))


def same_place(a, b, slack=12):
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) <= slack


def new_passenger(boxes, sig, near, old):
    """Different cards in different places. A card that was only dragged still looks the same."""
    return bool(boxes and near) and not any(
        same_place(b, o, 16) or abs(x - y).mean() < 2.5
        for b, x in zip(boxes, sig) for o, y in zip(near, old))


def spot(place, box, w, h, n=1):
    """Where our panel goes, in Tk's units: clear of what the game shows there, however big it draws it."""
    x0, y0, x1, y1 = box
    W, H = (x1 - x0) * n, (y1 - y0) * n
    k = (y1 - y0) / 1080
    at = lambda part: (lens.scaled if c.ui != 1 else lens.usual)(part, W, H)
    if place == "Top left":                         # under the menu buttons
        return x0 + int(8 * k), y0 + int(66 * k)
    if place == "Left":
        return x0 + int(8 * k), y0 + int((y1 - y0 - h) * .45)
    if place == "Driver":                           # above the box that says what's next
        l, t, r, b = lens.back("driver", W, H, lens.usual("driver", W, H))      # which may have been moved
        x = max(x0 + int(8 * k), min(x0 + int(r / n), x1 - int(8 * k)) - w)
        up = y0 + int(t / n - 8 * k) - h
        return x, up if up > y0 + 60 * k else y0 + int(b / n + 8 * k)
    if place == "Top right":                        # between the clock and the coins
        return x1 - int((W - at("points")[0]) / n + 8 * k) - w, y0 + int(4 * k)
    # beside the list of valid tickets, never over it, and above the buttons if there's no room next to them
    x, y = x1 - int((W - at("types")[0]) / n + 11 * k) - w, y1 - int(8 * k) - h
    _, top, right, _ = at("buttons")
    if x < x0 + right / n + 6 * k:
        y = y0 + int(top / n - 32 * k * c.ui) - h
    return max(x0, x), max(y0, y)


def touches(b, game, other):
    """True if a box inside the game overlaps one on the screen."""
    return (b[0] + game[0] < other[2] and b[2] + game[0] > other[0] and b[1] + game[1] < other[3] and b[3] + game[1] > other[1])


def remind(q, result, since, hinted, button, nudge=False):
    """Add the keys to the panel once a ticket has been open a while. Returns the reminder showing."""
    if not (result and settings["keys"]) or not nudge and (not settings["hint"] or time.perf_counter() - since < HINT):
        return hinted
    kind, title, why, box = result
    tip = keys.hint(kind, why[:1] and why[0][0] == "No ticket", c.is_rejecting(button))
    if tip != hinted:
        q.put((kind, title, list(why) + [("", tip)], box))
    return tip


def touch(table, result):
    """Note that the open ticket is still open, and whether it's invalid."""
    table.invalid = bool(result) and result[0] == c.INVALID
    if table.ticket:
        if not table.recent or table.recent[-1][0] != table.ticket:
            table.recent = table.recent[-4:] + [[table.ticket, 0]]
        table.recent[-1][1] = time.perf_counter()


def just_closed(recent, now):
    """The ticket the game means when it says one was judged wrongly: the last to close."""
    closed = [r for r in recent if now - r[1] > .15]
    if closed and (now - closed[-1][1] < 4 or closed[-1] is recent[-1]):
        return closed[-1][0]
    return recent[-1][0] if recent else None


def record(t, verdict, why, rules, sched, how, age):
    """Everything needed to work out later why a ticket got the result it did."""
    day = lambda d: d.isoformat() if d else ""
    return {"verdict": verdict, "why": [f"{a}: {b}" for a, b in why], "train": sched.train,
            "kind": t.kind if t else "", "from": t.origin if t else "", "to": t.dest if t else "",
            "day": day(t.day) if t else "", "other_day": day(t.other_day) if t else "", "first": bool(t and t.first),
            "discount": t.discount if t else "", "card": t.card if t else "", "card_until": day(t.card_until) if t else "",
            "today": day(rules.today), "returns_until": day(rules.returns_until), "allowed": list(rules.allowed),
            "blocked": list(rules.blocked), "first_area": bool(rules.first_area), "stops": sched.ordered(),
            "stops_complete": sched.complete, "dated": t.dated if t else "", "codes": list(t.codes) if t else [], "read": t.raw if t else "", "how": how, "ms": round(age * 1000)}


def guard_box():
    """The game while you're a guard. In driver mode nothing to do with tickets should look at it."""
    return None if settings["mode"] == "Driver" else roblox_box()


def worker(q, table, stop):
    grab, reader = Eyes(Grabber(), table), ThreadPoolExecutor(1)
    c.warm_up()
    memo, near, done, opened, read_at, shown = {}, [], None, None, 0.0, None
    picked, fix, result = (None, "", []), False, None
    resized = table.resized
    since, hinted = 0.0, ""                     # when this result came up, and the reminder on it
    locked, smart, gone = None, None, None      # locked: this ticket has had its one result
    while not stop.is_set():
        try:
            box = guard_box()
            if not box:
                table.marks, table.alarm = [], None
                stuck = system.problem()
                q.put(("SOON", "Needs your permission", [("", stuck)], None) if stuck else ("IDLE", "Waiting for Roblox", [], None))
                time.sleep(.3)                      # alt-tabbed: the same ticket may still be open
                continue
            x0, y0, x1, y1 = c.prompt_box(box[2] - box[0], box[3] - box[1])
            button = lens.see(grab, box, "buttons", (x0, y0, x1, y1))
            if not c.is_prompt(button):
                table.marks, table.alarm = [], None
                # Still the same ticket if its cards haven't gone, or the button only blinked.
                if opened:
                    now = time.perf_counter()
                    gone = gone or now
                    img = frame(grab, box, "cards")
                    at = c.find_smartcard(img) if smart else None
                    still = any(same_place(b, o) for b in c.find_cards(img) for o in near) or (
                        at is not None and same_place(at, smart))
                    if now - gone < (4 if still else .25):
                        time.sleep(.03)
                        continue
                if result and result[0] == c.CHECK and table.journeys:      # never sure, but still a passenger
                    table.journeys.ticket(table.now.train, c.CHECK, fix)
                locked = smart = gone = result = table.ticket = None
                table.invalid = table.nudge = False
                fix = False
                sched = table.now
                state = "schedule complete" if sched.complete else (
                    "can't read every stop" if sched.fits else "scroll the schedule top to bottom")
                if not sched.stops and sched.seen and not sched.seen["rows"]:
                    state = "can't read the timetable. If it's open, click the cog, then Debug"
                line = table.watch.line if table.watch else None
                if line and settings["advice"]:
                    q.put(("SOON" if line[2] else "IDLE", line[0], [("", line[1])], box, line[3]))
                else:
                    q.put(("IDLE", "Ready for tickets" if sched.complete else "Reading the timetable",
                           [("", f"{len(sched.stops)} stations, {state}")], box))
                done = opened = None
                table.busy = False
                memo.clear()
                near = []
                time.sleep(.03)
                continue

            if resized != table.resized:                # what's been read of this ticket was from the wrong places
                resized, fix = table.resized, bool(locked)
                locked = done = result = opened = None
                near, table.marks = [], []
                memo.clear()
            touch(table, result)
            if table.watch and table.watch.blocking and settings["guard"]:
                table.marks, table.busy, gone = [], False, None
                if table.alarm is None:
                    size = box[2] - box[0], box[3] - box[1]
                    at = keys.where(*size)
                    b = keys.edges(grab, box)
                    if not b:                           # go by where the writing is
                        b = keys.button_box(lens.see(grab, box, "buttons", at))
                        b = b and lens.back("buttons", *size, (at[0] + b[0], at[1] + b[1], at[0] + b[2], at[1] + b[3]))
                    table.alarm = b and (box[0] + b[0], box[1] + b[1], box[0] + b[2], box[1] + b[3]) or ()
                q.put(("STOP", "NOT NOW!", [("", "You're guarding. Cancel this ticket."), ("", table.watch.blocking)], box))
                if not locked:
                    opened = done = result = None
                time.sleep(.06)
                continue
            if table.alarm is not None:                 # guarding is over: carry on where we were
                table.alarm = None
                if locked and result:
                    q.put(result)
                    hinted = ""
            now = time.perf_counter()
            opened, gone = opened or now, None
            table.busy = not done and now - opened < 2
            img = lens.whole(grab, box)
            boxes = c.find_cards(img)
            sig, version = signature(img, boxes), table.version
            if locked:
                late = locked == "missing" and len(boxes) > len(near)       # the Fourthcard turned up after all
                size = box[2] - box[0], box[3] - box[1]
                under = table.cover and any(touches(lens.back("ticket", *size, b), box, table.cover) for b in near)
                if under or not late and not new_passenger(boxes, sig, near, done[1]):
                    # keep the highlights on the cards if they're dragged; stop once an error is picked
                    table.marks = [] if c.is_rejecting(button) and not picked[1] == "No ticket" else pointers(
                        picked[2], picked[0], boxes, img.size, box)
                    hinted = remind(q, result, since, hinted, button, table.nudge)
                    time.sleep(.06)
                    continue
                table.marks = []
                time.sleep(.05)                     # let the old highlights clear before reading
                fix = late                          # the next result replaces this one
                if not late:
                    table.ticket = None
                    memo.clear()
                    opened = now
                locked = done = result = None
                continue
            # a smartcard on its own has no flat card to compare, so look again now and then
            if done and done[0] == version and not moved(done[1], sig) and (boxes or now - read_at < .8):
                hinted = remind(q, result, since, hinted, button, table.nudge)
                time.sleep(.06)
                continue
            if done and new_passenger(boxes, sig, near, done[1]):
                memo.clear()
                opened, result, table.ticket = now, None, None
            near = boxes

            # read it, and meanwhile look again to see whether the cards have stopped moving
            reading = reader.submit(c.read_quick, img, boxes, memo)
            time.sleep(.01)
            again = frame(grab, box, "cards")
            boxes2 = c.find_cards(again)
            t, rules, ok = reading.result()
            read_at = time.perf_counter()
            if boxes2 != boxes or moved(sig, signature(again, boxes2)):
                continue                            # cards were still sliding in
            how = "quick"
            none = not boxes and t is None and c.no_ticket(img)
            if not ok and not none:
                t, how = c.read_ticket(img, boxes, memo), "careful"
            if rules.today:
                panel = (rules.today, rules.returns_until)
                table.panel = panel
            elif getattr(table, "panel", None):     # a popup is covering the date
                rules.today, rules.returns_until = table.panel

            tap = False
            if none:
                verdict, why = c.INVALID, [("No ticket", "kick them off the train")]
            elif t:
                verdict, why = c.check(t, rules, table.now)
            else:
                tap = c.find_smartcard(img) is not None or c.smartcard_waiting(img)
                verdict, why = c.CHECK, [("Smartcard", "tap it to scan")] if tap else [("Ticket", "can't read this one")]
            if tap:
                opened = result = None              # time it from the tap
                q.put(("BUSY", "Tap the smartcard to scan it", [], box))
                time.sleep(.03)
                continue

            # A card may still be arriving: say so quietly instead of calling it too early.
            age = time.perf_counter() - opened
            missing = any("no card shown" in m for _, m in why) and len(why) == 1
            unclear = verdict == c.CHECK and any("can't read" in m for _, m in why)
            if missing and age < .8 or unclear and age < 1.2:
                result = None
                q.put(("BUSY", "Reading...", [], box))
                continue
            if result != (verdict, verdict, why, box):
                table.nudge = False
                result, since, hinted = (verdict, verdict, why, box), time.perf_counter(), ""
                q.put(result)
                if table.tickets:
                    table.ticket = table.tickets.put(table.ticket, record(t, verdict, why, rules, table.now, how, age), img)
                touch(table, result)
            done = (version, sig)
            smart = c.find_smartcard(img) if not none else None
            title, colour = memo.pop("title", ("", None))
            if t and t.discount and c.same(title, t.discount, 95) and c.colours.learn(t.discount, colour):
                note(f"learned: {t.discount} Fourthcards are {c.colours.known[t.discount]}")
            if verdict != c.CHECK:                  # certain: one beep, and it stays until the ticket closes
                beep(verdict)
                if t and t.codes:
                    for new in c.codes.learn(t):
                        note(f"learned: {new}")
                if table.journeys:
                    table.journeys.ticket(table.now.train, verdict, fix)
                fix = False
                locked = "missing" if missing else "final"
                picked = (t, why[0][0] if why else "", why if verdict == c.INVALID else [])
                table.marks = pointers(picked[2], t, boxes, img.size, box)
            line = f"{verdict} | {t} | {why} | allowed={rules.allowed} blocked={rules.blocked} first_area={rules.first_area}"
            if t and t.raw and ("advance" in t.kind.lower() or verdict == c.CHECK):
                line += f" | text: {t.raw}"
            if line != shown:
                shown = line
                note(f"{age * 1000:.0f}ms {how} | " + line)
        except Exception:
            note(traceback.format_exc())
            result = None
            q.put((c.CHECK, "CHECK", [("Reader", "error, see log.txt")], None))
            done = None
            time.sleep(1)


def aim(marks, cur):
    """Line from the cursor to the edge of the nearest box, or None once the cursor is on one."""
    best = None
    for l, t, r, b in marks:
        x, y = min(max(cur[0], l), r), min(max(cur[1], t), b)
        far = ((cur[0] - x) ** 2 + (cur[1] - y) ** 2) ** .5
        if best is None or far < best[0]:
            best = far, x, y
    if best is None or best[0] < 30:
        return None
    far, x, y = best
    gap = 16 / far                                  # keep clear of the pointer itself
    return (int(cur[0] + (x - cur[0]) * gap), int(cur[1] + (y - cur[1]) * gap), x, y)


class Highlights:
    """Boxes, and a line to them, on top of the game. Clicks pass straight through."""
    CLEAR, EDGE = system.clear("#010203"), 8
    PULSE, FROM = 1.8, 34                           # three quick shrinking pulses, from this far out

    def __init__(self, root, count=6):
        self.born, self.last = None, None
        self.wins = [self._window(root) for _ in range(count)]
        self.line = self._window(root)
        self.line_at = None

    def _window(self, root):
        w = tk.Toplevel(root)
        w.overrideredirect(True)
        w.geometry("10x10+-9000+-9000")
        cv = tk.Canvas(w, bg=self.CLEAR, highlightthickness=0)
        cv.pack(fill="both", expand=True)
        h = system.float_window(w, through=True, clear=self.CLEAR, alpha=.75)
        self._place(h, -9000, -9000, 10, 10)
        return cv, h

    _place = staticmethod(system.place)

    def show(self, marks, game=None):
        now, colour = time.perf_counter(), settings.COLOURS[settings["colour"]]
        marks = marks if settings["boxes"] else []
        self.born = (self.born or now) if marks else None
        age = now - self.born if marks else 9
        out = int(self.FROM * (1 - age * 3 / self.PULSE % 1)) if age < self.PULSE and settings["pulse"] else 0
        if (marks, out, colour) != self.last:
            self.last = marks, out, colour
            for i, (cv, h) in enumerate(self.wins):
                cv.delete("all")
                if i >= len(marks):
                    self._place(h, -9000, -9000, 10, 10)
                    continue
                l, t, r, b = marks[i]
                e = self.EDGE + out
                W, H = r - l + 2 * e, b - t + 2 * e
                self._place(h, l - e, t - e, W, H)
                cv.create_rectangle(1, 1, W - 2, H - 2, outline="white", width=2)
                cv.create_rectangle(5, 5, W - 6, H - 6, outline=colour, width=6)

        x, y = system.cursor()
        on = marks and game and game[0] <= x < game[2] and game[1] <= y < game[3]
        line = aim(marks, (x, y)) if on and settings["arrow"] else None
        if line != self.line_at:
            self.line_at = line
            cv, h = self.line
            cv.delete("all")
            if not line:
                self._place(h, -9000, -9000, 10, 10)
                return
            x0, y0, x1, y1 = line
            x, y = min(x0, x1) - 24, min(y0, y1) - 24
            self._place(h, x, y, abs(x1 - x0) + 48, abs(y1 - y0) + 48)
            ends = x0 - x, y0 - y, x1 - x, y1 - y
            cv.create_line(*ends, fill="white", width=9, arrow="last", arrowshape=(26, 30, 12))
            cv.create_line(*ends, fill=colour, width=5, arrow="last", arrowshape=(22, 25, 9))


class Alarm:
    """What happens if a ticket is opened while guarding: a siren, a banner, and the button covered."""

    def __init__(self, root):
        self.on, self.since, self.lit = None, 0, None
        self.frame, self.frame_h = self._window(root, True)
        self.cover, self.cover_h = self._window(root, False)
        self.art = tk.Canvas(self.frame, bg=Highlights.CLEAR, highlightthickness=0)
        self.art.pack(fill="both", expand=True)
        tk.Label(self.cover, text="GUARDING", bg="#d62830", fg="white", font=system.ui("black", 12)).pack(fill="both", expand=True)

    def _window(self, root, through):
        w = tk.Toplevel(root, bg=Highlights.CLEAR if through else "#d62830")
        w.overrideredirect(True)
        w.geometry("10x10+-9000+-9000")
        w.pack_propagate(False)
        # The banner lets clicks through, the cover doesn't. The cover is left out of screen grabs,
        # so the reader still sees the button underneath.
        h = system.float_window(w, True, Highlights.CLEAR, .9) if through else system.float_window(w, hidden=True)
        Highlights._place(h, -9000, -9000, 10, 10)
        return w, h

    def show(self, button, game):
        now = time.perf_counter()
        if button is None:
            if self.on is not None:
                self.on = self.lit = None
                for h in (self.frame_h, self.cover_h):
                    Highlights._place(h, -9000, -9000, 10, 10)
                system.hush()
            return
        x0, y0, x1, y1 = game
        k = (y1 - y0) / 1080
        if self.on is None:
            self.since = now
            f = sound("alarm.wav")
            if settings["sound_alarm"] and f.exists():
                system.play(f, loop=True)
            Highlights._place(self.frame_h, x0, y0, x1 - x0, y1 - y0)
        elif self.since and now - self.since > 8:       # long enough to get the message
            self.since = 0
            system.hush()
        if button != self.on and button:
            l, t, r, b = button
            Highlights._place(self.cover_h, l, t, r - l, b - t)
        self.on = button
        lit = int(now / .5) % 2                         # one slow blink a second, not a strobe
        if lit != self.lit:
            self.lit, cv = lit, self.art
            cv.delete("all")
            W, H, red = x1 - x0, y1 - y0, "#ff1f2d" if lit else "#a3101a"
            cv.create_rectangle(3, 3, W - 4, H + 9, outline=red, width=7)
            l, t, r, b = W / 2 - 430 * k, 128 * k, W / 2 + 430 * k, 262 * k
            cv.create_rectangle(l, t, r, b, fill=red, outline="white", width=4)
            cv.create_text(W / 2, t + 48 * k, text="STOP! YOU'RE GUARDING", fill="white", font=system.ui("black", -int(56 * k)))
            cv.create_text(W / 2, t + 104 * k, text="Cancel the ticket and watch the doors", fill="white", font=system.ui("semi", -int(26 * k)))


def main(screen=None):
    """screen: the starting window, if there is one."""
    system.hurry()
    LOG.write_text("")
    root = screen.root if screen else tk.Tk()
    root.title("Ticket checker panel")
    root.overrideredirect(True)
    root.geometry("10x10+-9000+-9000")
    root.deiconify()
    clear = system.clear("#%02x%02x%02x" % panel.CLEAR)
    root.configure(bg=clear)
    face = tk.Label(root, bg=clear, bd=0, highlightthickness=0)
    face.pack(fill="both", expand=True)

    q, stop, reset = queue.Queue(), threading.Event(), threading.Event()
    c.Schedule.fix = settings["names"]
    c.stations.add(settings["names"].values())
    c.stations.refresh()
    lens.areas = lens.sane(settings["areas"])
    if lens.areas != settings["areas"]:
        settings.set("areas", lens.areas)
    table = Timetable(stop, reset)
    table.journeys = Journeys()
    table.tickets = Tickets()
    times = trip.Times()
    hwnd = system.float_window(root, clear=clear, alpha=.96)
    system.ask(settings["keys"])
    table.start()
    table.watch = trip.Watch(table, stop, Grabber, guard_box, note, times, table.journeys, lambda: settings["back"])
    about = [None]

    def judged(title, why, new):
        if new:                                         # later looks only fill in the reasons
            about[0] = just_closed(table.recent, time.perf_counter())
        if about[0]:
            table.tickets.judged(about[0], title, why)
    table.watch.judged = judged
    table.watch.start()
    threading.Thread(target=worker, args=(q, table, stop), daemon=True).start()
    keys.Keys(stop, Grabber, guard_box, in_front, lambda: settings["keys"], note,
              guarding=lambda: bool(table.watch.blocking and settings["guard"]),
              invalid=lambda: table.invalid, refused=lambda: setattr(table, "nudge", True)).start()
    cab = driver.Driver(stop, Grabber, roblox_box, settings, note)
    cab.start()
    marks, alarm = Highlights(root), Alarm(root)

    def new_train():
        reset.set()
        table.watch.trip.forget()
        table.journeys.finish()

    again = []                                          # set to restart: how to start the next copy
    updates = update.Checker(stop, lambda: settings["updates"], lambda: bool(system.playing()), lambda: again.append("--idle"))
    updates.now = lambda: again.append("--update")
    updates.start()
    finder = debug.Debug(root, settings, table, Highlights.CLEAR)
    window = panel.Window(root, settings, table.journeys, times, new_train, table.tickets, updates, table, finder,
                          lambda: again.append("--restart"))
    pop = notice.Update(root, lambda: again.append("--update") if updates.updater.can else webbrowser.open(update.PAGE), updates.updater.can)
    end, ask = notice.Summary(root), notice.Scroll(root)
    choose = notice.Choose(root, settings)
    short = notice.Shortcuts(root, settings)
    window.shortcuts = shortcut.can() and (lambda: short.show(state["box"]))
    tell = notice.Report(root, table.tickets, lambda t: news.report(t, t["shot"] and table.tickets.folder / t["shot"]))
    lesson = tutorial.Tutorial(root, settings)
    lesson.fix = finder.show
    window.teach = lambda mode: lesson.show(mode, state["box"])
    choose.picked = lambda: state.update(teach=True)
    chip = notice.Chip(root, lambda: choose.show(state["box"]))
    machine = sell.Machine(root, lambda at: setattr(table, "cover", at))
    state = {"box": (0, 0, root.winfo_screenwidth(), root.winfo_screenheight()), "last": None, "hot": {}, "item": None, "since": None, "top": 0,
             "mode": settings["mode"], "teach": False}       # teach: just picked what to do, so show them how

    def under(e):
        """What the mouse is over on the panel."""
        x, y = e.x * system.sharp(), e.y * system.sharp()
        return next((name for name, (l, t, r, b) in state["hot"].items() if l <= x <= r and t <= y <= b), None)

    def click(e):
        name = under(e)
        if name == "flag":
            t = table.ticket and table.tickets.get(table.ticket)
            if t:
                table.tickets.mark(t["id"], "" if t["wrong"] else "Something else")
                tell.close()
                if t["wrong"]:                          # just marked, so offer to report it
                    tell.ask(t, state["box"])
            system.back_to_game()
        elif name == "settings":
            window.show("Settings" if settings["mode"] == "Driver" else None)
        elif name == "mode":
            choose.show(state["box"])
        elif name == "sell":
            now = table.now
            here = now.rows.get(now.current)
            machine.show(table.ticket and table.tickets.get(table.ticket), now.ordered(), here and here.name, state["box"],
                         200 if settings["place"] == "Top right" else 60)
            system.back_to_game()
        elif name:
            root.destroy()
    face.bind("<Button-1>", click)
    face.bind("<Motion>", lambda e: face.config(cursor="hand2" if under(e) else "arrow"))

    def units(box):
        """From screen pixels to what Tk draws in: half as many on a Mac's Retina screen."""
        n = system.scale()
        return box if n == 1 else tuple(int(v / n) for v in box)

    def tick():
        if again:
            root.destroy()
            return
        if time.perf_counter() - state["top"] > .25:    # other always-on-top programs can get over it
            system.keep_on_top()
            state["top"] = time.perf_counter()
        item = None
        while not q.empty():
            item = q.get()
        item = item or state["item"]
        state["item"] = item
        drive = cab.says()                              # in the cab it only comes up near a station
        if drive == "hide":
            if state["last"] != drive:
                state["last"] = drive
                system.place(hwnd, -9000, -9000, 10, 10)
            item = None
        elif drive:
            item = None
            x0, y0, x1, y1 = state["box"] = units(cab.box)
            n, k = system.sharp(), (y1 - y0) / 1080 * settings.SIZES[settings["driver_size"]]
            what = drive, state["box"], k, settings["driver_place"]
            if what != state["last"]:
                if state["last"] == "hide" and settings["driver_sound"]:
                    window.chime.play()
                state["last"] = what
                pic, state["hot"] = driver.card(drive, k * n)
                w, h = round(pic.width / n), round(pic.height / n)
                place = settings["driver_place"]
                x, y = spot("Driver" if place == "By the next stop" else place, state["box"], w, h, system.scale())
                system.place(hwnd, x, y, w, h)
                system.show(face, hwnd, pic, panel.CLEAR)
        # with the panel away, somewhere to press to switch
        if drive == "hide" and settings["driver_switch"] and cab.box:
            x0, y0, x1, y1 = units(cab.box)
            k = (y1 - y0) / 1080
            x, y = spot("Driver", (x0, y0, x1, y1), round(78 * k), round(24 * k), system.scale())
            chip.tick((x + round(78 * k), y + round(24 * k), k))
        else:
            chip.tick(None)
        open_now = table.ticket and table.tickets.get(table.ticket)
        flag = bool(open_now and open_now["wrong"]) if open_now else None
        route = item and item[0] in panel.SAYS and open_now and (open_now["from"], open_now["to"], open_now["kind"] + (
            f", {open_now['discount']} Fourthcard" if open_now["discount"] else "")) or None
        # a new result lights up for a moment, so it catches your eye
        if not item or item[0] not in panel.SAYS:
            state["since"] = None
        elif state["since"] is None or state["since"][0] != item[0]:
            state["since"] = item[0], time.perf_counter()
        age = time.perf_counter() - state["since"][1] if state["since"] else 9
        flash = next((v for end, v in ((.08, 1), (.16, .6), (.24, .3)) if age < end), 0)
        item = item and (settings["sell"] and not machine.open, route, flash, flag, item[:4], round(item[4], 2) if len(item) > 4 and item[4] is not None else None, settings["place"])
        if item and item != state["last"]:
            state["last"] = item
            offer, route, flash, flag, (kind, title, why, box), part, place = item
            state["box"] = units(box) if box else state["box"]
            x0, y0, x1, y1 = state["box"]
            k, n = (y1 - y0) / 1080 if y1 > y0 else 1, system.sharp()
            pic, state["hot"] = panel.render(kind, title, [f"{a}: {b}" if a else b for a, b in why], part, k * n, flag=flag, trip=route, flash=flash, sell=offer)
            w, h = round(pic.width / n), round(pic.height / n)
            x, y = spot(place, state["box"], w, h, system.scale())
            system.place(hwnd, x, y, w, h)
            system.show(face, hwnd, pic, panel.CLEAR)
        if settings["mode"] != state["mode"]:           # switched from the window
            state["mode"], state["teach"] = settings["mode"], True
        lesson.away = bool(table.ticket or table.alarm is not None or table.watch.blocking)
        if state["teach"] and not (choose.win or short.win or lesson.win or lesson.away):
            state["teach"] = False
            if not settings["taught_" + state["mode"].lower()]:
                lesson.show(state["mode"], state["box"])
        marks.show([units(m) for m in table.marks], state["box"])
        finder.tick()
        tell.run_down()
        quiet = table.ticket or table.busy or table.alarm is not None or lesson.win
        working = table.box and not drive and (table.now.stops or table.watch.guarding or table.ticket) and not lesson.win
        ask.tick(table.now, settings["scroll"] and settings["mode"] == "Guard" and working and table.alarm is None, state["box"])
        pop.tick(settings["updates"] and updates.ready, quiet or ask.win, state["box"])
        over = settings["summary"] and table.journeys.done
        if over and (over["started"] != end.shown or end.win):
            end.tick(over, table.tickets.told(over["started"]), quiet, state["box"])
        alarm.show(table.alarm and units(table.alarm), state["box"])
        root.after(15, tick)

    tick()
    if not {"--restart", "--update", "--idle"} & set(sys.argv):   # a fresh start, not one in the middle of a trip
        def ask_mode():
            choose.show(state["box"])
        first = shortcut.can() and not settings["shortcuts"]
        root.after(400, lambda: short.show(state["box"], ask_mode) if first else ask_mode())
    if screen:
        screen.ready(lambda: window.show("Changelog"))
    root.mainloop()
    stop.set()
    if again:
        update.relaunch(again[0])


if __name__ == "__main__":
    main()

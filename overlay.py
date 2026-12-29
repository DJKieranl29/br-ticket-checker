"""Always-on-top ticket verdict for British Railway on Roblox. Run start.bat."""
import copy
import ctypes
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import traceback
from concurrent.futures import ThreadPoolExecutor
import winsound
from ctypes import wintypes
from pathlib import Path

import numpy as np
from PIL import Image, ImageTk

import checker as c
import keys
import panel
import trip
import update
from store import Journeys, Settings, Tickets
from grab import Grabber

u = ctypes.windll.user32
ctypes.windll.shcore.SetProcessDpiAwareness(2)
u.FindWindowW.restype = u.GetForegroundWindow.restype = u.GetParent.restype = wintypes.HWND
u.WindowFromPoint.restype, u.WindowFromPoint.argtypes = wintypes.HWND, [wintypes.POINT]
u.GetAncestor.restype, u.GetAncestor.argtypes = wintypes.HWND, [wintypes.HWND, wintypes.UINT]
u.IsIconic.argtypes = [wintypes.HWND]
u.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
u.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]

settings = Settings()
LOG = Path(__file__).with_name("log.txt")
HINT = 7                                            # seconds on one ticket before a reminder of the keys
OURS = set()                                        # our own windows that may sit over the game
SOUNDS = {c.VALID: "valid.wav", c.INVALID: "invalid.wav", c.CHECK: "scan.wav"}


def beep(verdict):
    if not settings["sound_valid" if verdict == c.VALID else "sound_invalid"]:
        return
    f = Path(__file__).with_name(SOUNDS[verdict])
    if f.exists():
        winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)


def roblox_box():
    """Screen box of the Roblox window while it can be seen, even if you last clicked elsewhere."""
    h = u.FindWindowW("WINDOWSCLIENT", "Roblox") or u.FindWindowW(None, "Roblox")
    if not h or u.IsIconic(h):
        return None
    r, p = wintypes.RECT(), wintypes.POINT(0, 0)
    u.GetClientRect(h, ctypes.byref(r))
    u.ClientToScreen(h, ctypes.byref(p))
    if r.right <= 600:
        return None
    if u.GetForegroundWindow() != h:
        # the places we read from must be showing the game, not a window on top of it
        for fx, fy in ((.53, .977), (.5, .4), (.35, .6), (.65, .6), (.05, .93), (.965, .95)):
            at = wintypes.POINT(p.x + int(r.right * fx), p.y + int(r.bottom * fy))
            if u.GetAncestor(u.WindowFromPoint(at), 2) not in OURS | {h}:
                return None
    return p.x, p.y, p.x + r.right, p.y + r.bottom


def in_front():
    h = u.FindWindowW("WINDOWSCLIENT", "Roblox")
    return bool(h) and u.GetForegroundWindow() == h


def note(line):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + line + "\n")


def frame(grab, box, *parts):
    """A window-sized picture with only the parts we need filled in."""
    W, H = box[2] - box[0], box[3] - box[1]
    k = H / 1080
    where = {
        "cards": (int(W * .12), int(H * .12), int(W * .88), int(H * .93)),
        "hint": (int(W / 2 - 190 * k), int(H - 80 * k), int(W / 2 + 190 * k), int(H - 42 * k)),
        "types": (int(W - 145 * k), int(H - 302 * k), W, H),
        "schedule": (0, int(H - 334 * k), int(212 * k), H)}
    img = Image.new("RGB", (W, H))
    for p in parts:
        x0, y0, x1, y1 = where[p]
        img.paste(grab((box[0] + x0, box[1] + y0, box[0] + x1, box[1] + y1)), (x0, y0))
    return img


class Timetable(threading.Thread):
    """Reads the schedule in the background, so a ticket never waits for it."""

    def __init__(self, stop, reset):
        super().__init__(daemon=True)
        self.stop, self.reset, self.now, self.version = stop, reset, c.Schedule(), 0
        self.busy = False                           # a ticket is being read right now
        self.marks = []                             # what to highlight, as boxes on the screen
        self.watch = None                           # follows the train between stations
        self.journeys = None                        # where results are counted
        self.tickets, self.ticket = None, None      # where tickets are kept, and the one open now
        self.invalid = self.nudge = False           # the open ticket is INVALID; E was pressed on it too soon
        self.recent = []                            # last few tickets: [id, last time its button was up]
        self.alarm = None                           # the button to cover, while a ticket is open mid-guarding

    def run(self):
        grab, last = Grabber(), None
        while not self.stop.is_set():
            try:
                box = roblox_box()
                if self.reset.is_set():
                    self.reset.clear()
                    self.now, last = c.Schedule(), None
                    self.version += 1
                img = frame(grab, box, "schedule") if box and not self.busy else None
                # white writing only, so the view behind the box doesn't count as a change
                text = np.asarray(img.crop((0, img.height * 2 // 3, img.width // 8, img.height)).convert("L")) > 165 \
                    if img else None
                if img and (last is None or last.shape != text.shape or (last != text).sum() > 25):
                    new = copy.deepcopy(self.now)
                    last = text if new.update(img) else None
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


def worker(q, table, stop):
    grab, reader = Grabber(), ThreadPoolExecutor(1)
    c.warm_up()
    memo, near, done, opened, read_at, shown = {}, [], None, None, 0.0, None
    picked, fix, result = (None, "", []), False, None
    since, hinted = 0.0, ""                     # when this result came up, and the reminder on it
    locked, smart, gone = None, None, None      # locked: this ticket has had its one result
    while not stop.is_set():
        try:
            box = roblox_box()
            if not box:
                table.marks, table.alarm = [], None
                q.put(("IDLE", "Waiting for Roblox", [], None))
                time.sleep(.3)                      # alt-tabbed: the same ticket may still be open
                continue
            x0, y0, x1, y1 = c.prompt_box(box[2] - box[0], box[3] - box[1])
            button = grab((box[0] + x0, box[1] + y0, box[0] + x1, box[1] + y1))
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
                locked = smart = gone = result = table.ticket = None
                table.invalid = table.nudge = False
                fix = False
                sched = table.now
                state = "schedule complete" if sched.complete else (
                    "can't read every stop" if sched.fits else "scroll the schedule top to bottom")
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

            touch(table, result)
            if table.watch and table.watch.blocking and settings["guard"]:
                table.marks, table.busy, gone = [], False, None
                if table.alarm is None:
                    x, y, x2, y2 = keys.where(box[2] - box[0], box[3] - box[1])
                    b = keys.button_box(grab((box[0] + x, box[1] + y, box[0] + x2, box[1] + y2)))
                    table.alarm = b and (box[0] + x + b[0], box[1] + y + b[1], box[0] + x + b[2], box[1] + y + b[3]) or ()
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
            img = grab(box)                         # one grab: each one waits its turn with Windows
            boxes = c.find_cards(img)
            sig, version = signature(img, boxes), table.version
            if locked:
                late = locked == "missing" and len(boxes) > len(near)       # the Fourthcard turned up after all
                if not late and not new_passenger(boxes, sig, near, done[1]):
                    # keep the highlights on the cards if they're dragged; stop once an error is picked
                    table.marks = [] if c.is_rejecting(button) and not picked[1] == "No ticket" else [
                        (box[0] + l, box[1] + tp, box[0] + r, box[1] + b)
                        for l, tp, r, b in c.spots(picked[2], picked[0], boxes, img.size)]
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
                table.marks = [(box[0] + l, box[1] + tp, box[0] + r, box[1] + b)
                               for l, tp, r, b in c.spots(picked[2], t, boxes, img.size)]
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
    CLEAR, EDGE = "#010203", 8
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
        w.attributes("-topmost", True, "-transparentcolor", self.CLEAR, "-alpha", .75)
        cv = tk.Canvas(w, bg=self.CLEAR, highlightthickness=0)
        cv.pack(fill="both", expand=True)
        w.update_idletasks()
        h = u.GetParent(w.winfo_id()) or w.winfo_id()
        # layered + see-through to the mouse + never takes focus + not in alt-tab
        u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x80000 | 0x20 | 0x08000000 | 0x80)
        self._place(h, -9000, -9000, 10, 10)
        return cv, h

    @staticmethod
    def _place(h, x, y, w, ht):
        """Straight through Windows: Tk resizes these but doesn't reliably move them."""
        u.SetWindowPos(h, -1, x, y, w, ht, 0x0010 | 0x0200)     # topmost, without taking focus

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

        at = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(at))
        on = marks and game and game[0] <= at.x < game[2] and game[1] <= at.y < game[3]
        line = aim(marks, (at.x, at.y)) if on and settings["arrow"] else None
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
        tk.Label(self.cover, text="GUARDING", bg="#d62830", fg="white", font=("Segoe UI Black", 12)).pack(fill="both", expand=True)
        # leave the cover out of screen grabs, so the reader still sees the button underneath
        u.SetWindowDisplayAffinity(self.cover_h, 0x11)
        OURS.add(self.cover_h)

    def _window(self, root, through):
        w = tk.Toplevel(root, bg=Highlights.CLEAR if through else "#d62830")
        w.overrideredirect(True)
        w.geometry("10x10+-9000+-9000")
        w.attributes("-topmost", True)
        if through:
            w.attributes("-transparentcolor", Highlights.CLEAR, "-alpha", .9)
        w.pack_propagate(False)
        w.update_idletasks()
        h = u.GetParent(w.winfo_id()) or w.winfo_id()
        # never takes focus, not in alt-tab; the banner also lets clicks through, the cover doesn't
        u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x08000000 | 0x80 | (0x80020 if through else 0))
        Highlights._place(h, -9000, -9000, 10, 10)
        return w, h

    def show(self, button, game):
        now = time.perf_counter()
        if button is None:
            if self.on is not None:
                self.on = self.lit = None
                for h in (self.frame_h, self.cover_h):
                    Highlights._place(h, -9000, -9000, 10, 10)
                winsound.PlaySound(None, winsound.SND_PURGE)
            return
        x0, y0, x1, y1 = game
        k = (y1 - y0) / 1080
        if self.on is None:
            self.since = now
            f = Path(__file__).with_name("alarm.wav")
            if settings["sound_alarm"] and f.exists():
                winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT)
            Highlights._place(self.frame_h, x0, y0, x1 - x0, y1 - y0)
        elif self.since and now - self.since > 8:       # long enough to get the message
            self.since = 0
            winsound.PlaySound(None, winsound.SND_PURGE)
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
            cv.create_text(W / 2, t + 48 * k, text="STOP! YOU'RE GUARDING", fill="white", font=("Segoe UI Black", -int(56 * k)))
            cv.create_text(W / 2, t + 104 * k, text="Cancel the ticket and watch the doors", fill="white", font=("Segoe UI Semibold", -int(26 * k)))


def main():
    # short bursts of work: don't queue behind everything else on a busy PC
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x8000)       # above normal
    LOG.write_text("")
    root = tk.Tk()
    root.title("Ticket checker panel")
    root.overrideredirect(True)
    root.geometry("10x10+-9000+-9000")
    clear = "#%02x%02x%02x" % panel.CLEAR
    root.configure(bg=clear)
    root.attributes("-topmost", True, "-alpha", .96, "-transparentcolor", clear)
    face = tk.Label(root, bg=clear, bd=0, highlightthickness=0)
    face.pack()

    q, stop, reset = queue.Queue(), threading.Event(), threading.Event()
    table = Timetable(stop, reset)
    table.journeys = Journeys()
    table.tickets = Tickets()
    times = trip.Times()
    root.update_idletasks()
    hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
    # never take focus from the game, and stay out of alt-tab
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000 | 0x80)
    table.start()
    table.watch = trip.Watch(table, stop, Grabber, roblox_box, note, times, table.journeys, lambda: settings["back"])
    about = [None]

    def judged(title, why, new):
        if new:                                         # later looks only fill in the reasons
            about[0] = just_closed(table.recent, time.perf_counter())
        if about[0]:
            table.tickets.judged(about[0], title, why)
    table.watch.judged = judged
    table.watch.start()
    threading.Thread(target=worker, args=(q, table, stop), daemon=True).start()
    keys.Keys(stop, Grabber, roblox_box, in_front, lambda: settings["keys"], note,
              guarding=lambda: bool(table.watch.blocking and settings["guard"]),
              invalid=lambda: table.invalid, refused=lambda: setattr(table, "nudge", True)).start()
    marks, alarm = Highlights(root), Alarm(root)

    def new_train():
        reset.set()
        table.watch.trip.forget()
        table.journeys.finish()

    again = []                                          # set to restart, which is when an update goes in
    updates = update.Checker(stop, lambda: settings["updates"], lambda: bool(
        u.FindWindowW("WINDOWSCLIENT", "Roblox") or u.FindWindowW(None, "Roblox")), lambda: again.append(1))
    updates.start()
    window = panel.Window(root, settings, table.journeys, times, new_train, table.tickets, updates)
    state = {"box": (0, 0, root.winfo_screenwidth(), root.winfo_screenheight()), "last": None, "hot": {}, "item": None}

    def click(e):
        for name, (l, t, r, b) in state["hot"].items():
            if l <= e.x <= r and t <= e.y <= b:
                if name == "flag":
                    t = table.ticket and table.tickets.get(table.ticket)
                    if t:
                        table.tickets.mark(t["id"], "" if t["wrong"] else "Something else")
                elif name == "settings":
                    window.show()
                else:
                    root.destroy()
                return
    face.bind("<Button-1>", click)
    face.bind("<Motion>", lambda e: face.config(cursor="hand2" if any(
        l <= e.x <= r and t <= e.y <= b for l, t, r, b in state["hot"].values()) else "arrow"))

    def tick():
        if again:
            root.destroy()
            return
        item = None
        while not q.empty():
            item = q.get()
        item = item or state["item"]
        state["item"] = item
        open_now = table.ticket and table.tickets.get(table.ticket)
        flag = bool(open_now and open_now["wrong"]) if open_now else None
        item = item and (flag, item[:4], round(item[4], 2) if len(item) > 4 and item[4] is not None else None, settings["place"])
        if item and item != state["last"]:
            state["last"] = item
            flag, (kind, title, why, box), part, place = item
            state["box"] = box or state["box"]
            x0, y0, x1, y1 = state["box"]
            k = (y1 - y0) / 1080 if y1 > y0 else 1
            pic, state["hot"] = panel.render(kind, title, [f"{a}: {b}" if a else b for a, b in why], part, k, flag=flag)
            state["pic"] = ImageTk.PhotoImage(pic)  # keep it, or Tk shows nothing
            face.config(image=state["pic"])
            if place == "Top right":                # between the clock and the coins
                x, y = x1 - int(236 * k) - pic.width, y0 + int(4 * k)
            else:                                   # beside the list of valid tickets, never over it
                x, y = x1 - int(154 * k) - pic.width, y1 - int(8 * k) - pic.height
            u.SetWindowPos(hwnd, -1, x, y, pic.width, pic.height, 0x0010 | 0x0200)
        marks.show(table.marks, state["box"])
        alarm.show(table.alarm, state["box"])
        root.after(15, tick)

    tick()
    root.mainloop()
    stop.set()
    if again:
        subprocess.Popen([sys.executable, str(Path(__file__).with_name("start.py")), "--update"], cwd=Path(__file__).parent)


if __name__ == "__main__":
    main()

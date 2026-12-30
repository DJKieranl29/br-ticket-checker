"""Driver mode: in the cab the panel stays away, and comes up when you're nearly at a station.

It goes by the box at the bottom right, which says what's next, when, and how far off it is.
"""
import re
import threading
import time
import traceback

import checker as c
import lens
from stations import stations

NEAR = .40                              # miles
MILES = {"mi": 1, "km": .621371, "yd": 1 / 1760, "ya": 1 / 1760, "ft": 1 / 5280, "fe": 1 / 5280, "me": 1 / 1609.34, "m": 1 / 1609.34}


def miles(text):
    """0.91 from "in 0.91 miles", or None."""
    m = re.search(r"(?i)\bin?\s*([\dOo]{1,4}(?:\s?[.,]\s?[\dOo]{1,2})?)\s*(mi|km|yd|ya|ft|fe|me|m\b)", text)
    if not m:
        return None
    n = re.sub(r"\s", "", m[1]).replace(",", ".").replace("O", "0").replace("o", "0")
    return float(n) * MILES[m[2].lower()]


def understand(lines, k=1.0):
    """{"way", "name", "platform", "due", "miles"} from the writing in the box, {} if there's only a clock beside
    something covering it, or None if it isn't the driver's box. Everything goes by where the due time is."""
    at = [(l[2].strip(), l[3][0] / k, (l[3][1] + l[3][3]) / 2 / k) for l in lines]
    far = next((d for text, _, _ in at if (d := miles(text)) is not None), None)
    clocks = sorted((y, x, re.sub(r"\D+", ":", text)) for text, x, y in at
                    if re.fullmatch(r"\d\d\s?[:.]\s?\d\d(\s?[:.]\s?\d\d)?", text))
    for down, right, due in clocks:
        name = next((text for text, x, y in at if x < right - 40 and abs(y - down) < 7 and len(c.norm(text)) > 2), "")
        if len(due) == 5 and name and miles(name) is None:
            near = lambda lo, hi: sorted((abs(y - down), text) for text, x, y in at if x < right - 40 and lo < y - down < hi)
            above, below = near(-24, -8), near(8, 26)
            name = re.sub(r"\s*[-\u2022.]\s*P\d+\w?$", "", name)
            return {"way": above[0][1] if above else "", "name": stations.find([name])[0] or name,
                    "platform": next((m[1] for _, text in below if (m := re.match(r"(?i)platform\s*(\w+)", text))), ""),
                    "due": due, "miles": far}
    return {} if clocks or far is not None else None


def look(grab, box):
    """What the driver's box says right now: see understand()."""
    W, H = box[2] - box[0], box[3] - box[1]
    pic = lens.see(grab, box, "driver", [int(v) for v in lens.usual("driver", W, H)])
    best = None
    for scale in (3, 2, 4):
        got = understand(c.ocr(pic, scale=scale, invert=True), H / 1080)
        if got and got["miles"] is not None:
            return got
        best = got if got or best is None else best
    return best


class Driver(threading.Thread):
    """Looks for the driver's box now and then, and follows it while it's there."""
    GONE = 4                            # seconds without it before you're not driving any more

    def __init__(self, stop, grabber, game_box, on, busy, note, clock=time.monotonic):
        super().__init__(daemon=True)
        self.stop, self.grabber, self.game_box, self.on, self.busy, self.note, self.clock = stop, grabber, game_box, on, busy, note, clock
        self.driving = self.near = False
        self.aside = 0.0                # until when the panel steps aside, to see what's under it
        self.tried = -99.0
        self.seen, self.next, self.box = None, {}, None

    def take(self, got, box):
        """What was just seen: see understand()."""
        now = self.clock()
        if got:
            self.seen, self.box = now, box
            self.driving = True
            if got["name"]:
                if got["name"] != self.next.get("name"):
                    self.near = False
                # one misread distance shouldn't make it jump about, so keep the last
                self.next = {**got, "miles": got["miles"] if got["miles"] is not None else self.next.get("miles")
                             if got["name"] == self.next.get("name") else None}
                if got["miles"] is not None:
                    self.near = got["miles"] <= NEAR
        elif got == {} and not self.driving and now - self.tried > 30:
            self.tried, self.aside = now, now + 2.5     # looks like it, but our panel is in the way
        if self.driving and now - self.seen > self.GONE:
            self.driving = self.near = False
            self.next = {}

    def says(self):
        """None when you aren't driving, "hide", or what the panel should show."""
        if not self.driving:
            return "hide" if self.clock() < self.aside else None
        if not self.near:
            return "hide"
        n = self.next
        way = "Passing" if "pass" in n["way"].lower() else "Next stop" if n["way"] else "Next"
        what = way + (f", platform {n['platform']}" if n["platform"] else "") + (f", due {n['due']}" if n["due"] else "")
        far = f"{n['miles']:.2f} miles away" if n["miles"] is not None else ""
        return "SOON" if way != "Passing" else "IDLE", n["name"], [("", what), ("", far)], self.box, \
            None if n["miles"] is None else round(min(1, max(0, 1 - n["miles"] / NEAR)), 2)

    def run(self):
        grab = self.grabber()
        while not self.stop.is_set():
            try:
                box = self.game_box() if self.on() and not self.busy() else None
                if box:
                    self.take(look(grab, box), box)
                elif self.driving or self.aside:
                    self.driving = self.near = False
                    self.aside, self.next = 0.0, {}
            except Exception:
                self.note(traceback.format_exc())
            self.stop.wait(.6 if self.driving or self.clock() < self.aside else 3)

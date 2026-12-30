"""Driver mode: the panel stays away, and a card comes up when you're nearly at a station.

It goes by the box at the bottom right, which says what's next, when, and how far off it is.
"""
import re
import shutil
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import checker as c
import lens
import system
from paths import DATA, sound
from stations import stations
from ui import font, glyph

MILES = {"mi": 1, "km": .621371, "yd": 1 / 1760, "ya": 1 / 1760, "ft": 1 / 5280, "fe": 1 / 5280, "me": 1 / 1609.34, "m": 1 / 1609.34}


def miles(text):
    """0.91 from "in 0.91 miles", or None."""
    m = re.search(r"(?i)\bin?\s*([\dOo]{1,4}(?:\s?[.,]\s?[\dOo]{1,2})?)\s*(mi|km|yd|ya|ft|fe|me|m\b)", text)
    if not m:
        return None
    n = re.sub(r"\s", "", m[1]).replace(",", ".").replace("O", "0").replace("o", "0")
    return float(n) * MILES[m[2].lower()]


def proper(text):
    """(station, platform) from "Tuffnell Town - P2"."""
    m = re.match(r"(.*?)\s*[-\u2013\u2022.]\s*P\s?(\d+\w?)$", text)
    name, platform = (m[1], m[2]) if m else (text, "")
    return stations.find([name])[0] or name, platform


def then(at, clocks):
    """(station, platform, due) of the one after, or None."""
    for down, right, due in clocks[:1]:
        name = next((text for text, x, y in at if x < right - 40 and abs(y - down) < 7 and len(c.norm(text)) > 2), "")
        if name:
            return (*proper(name), real(due))
    return None


HALF = "\u00bd"                           # half past the minute, which gets read as "1/2" or "h"


def clock(text):
    """"03:32", "03:32\u00bd" or "03:32:10" from what's been read, or "" if it isn't a time."""
    m = re.fullmatch(r"(\d\d)\s?[:.]\s?(\d\d)(?:\s?[:.]\s?(\d\d)|(\s*(?:1/2|[^\d\s:.,-][^\d:]{0,2})))?", text.strip())
    return "" if not m else f"{m[1]}:{m[2]}" + (f":{m[3]}" if m[3] else HALF if m[4] else "")


def real(text):
    """A time of day, or "" if there's no such time."""
    return text if re.fullmatch(r"([01]\d|2[0-3])(:[0-5]\d){1,2}" + HALF + "?", text) else ""


def seconds(text):
    return sum(int(n) * k for n, k in zip(text.rstrip(HALF).split(":"), (3600, 60, 1))) + 30 * text.endswith(HALF)


def understand(lines, k=1.0):
    """{"way", "name", "platform", "due", "miles"} from the writing in the box, {} if it can only be partly seen,
    or None if it isn't the driver's box. The miles are always to the top station, never to the one after "Then"."""
    at = sorted(((l[2].strip(), l[3][0] / k, (l[3][1] + l[3][3]) / 2 / k) for l in lines), key=lambda v: v[2])
    far = next((d for text, _, _ in at if (d := miles(text)) is not None), None)
    here = next((y for text, _, y in at if re.match(r"(?i)at\s?platform", text)), None)
    if here is not None:                                # it says that instead of how far
        far = 0.0
    clocks = [(y, x, clock(text)) for text, x, y in at if clock(text)]
    now = next((text for _, _, text in clocks if len(text) == 8), "")
    clocks = [v for v in clocks if len(v[2]) < 8]
    if not clocks and not now and far is None:
        return None
    left = [(text, y) for text, x, y in at if len(c.norm(text)) > 2 and not re.match(r"(?i)expt", text) and not re.match(r"[\d:. ]+$", text) and miles(text) is None
            and (not clocks or x < max(v[1] for v in clocks) - 40)]
    split = next((y for text, y in left if re.match(r"(?i)then\b", text)), None)
    if split is None:                                   # that line wasn't read: way, station and platform come before it
        split = left[3][1] - 7 if len(left) > 3 else 999
    foot = here if here is not None else next((y for text, _, y in at if miles(text) is not None), None)
    if foot is not None:                                # the one after is right above the miles, the next one isn't
        split = min(split, foot - 45)
    top = [v for v in left if v[1] < split]
    platform = next((y for text, y in top if re.match(r"(?i)platform\b", text)), None)
    row = next((v for v in clocks if v[0] < split - 7 and (platform is None or v[0] < platform)), None)
    if row:
        name = next((v for v in top if abs(v[1] - row[0]) < 7), None)
    else:                                               # its time wasn't read: it's the one just above the platform
        name = next((v for v in top if platform is not None and 8 < platform - v[1] < 26), None)
    if not name or re.match(r"(?i)(platform|then)\b", name[0]):
        return {}
    down = name[1]
    return {"way": next((text for text, y in reversed(top) if -24 < y - down < -8), ""), "name": proper(name[0])[0],
            "platform": next((m[1] for text, y in top if 8 < y - down < 26 and (m := re.match(r"(?i)platform\s*(\w+)", text))), ""),
            "due": real(row[2]) if row else "", "miles": far, "here": here is not None, "now": real(now), "at": down,
            "then": then(at, [v for v in clocks if v[0] > split]) if split < 999 else None}


def upright(pic):
    """The same writing stood up straight. The game slants it for a station you're passing, and then a 1 looks like a 7."""
    g = np.asarray(pic.convert("L"), float)
    g = np.clip(g - np.median(g) - 40, 0, None)
    rows = np.arange(g.shape[0]) - g.shape[0] / 2
    best = 0, 0.0
    for lean in (0, .1, .14, .18, .22, .26, .3):        # upright strokes pile up in the fewest columns
        pile = np.zeros(g.shape[1])
        for row, dy in zip(g, rows):
            pile += np.roll(row, round(dy * lean))
        best = max(best, (float((pile ** 2).sum()), lean))
    if not best[1]:
        return pic
    lean, mid = best[1], pic.height / 2
    return pic.transform(pic.size, Image.AFFINE, (1, -lean, lean * mid, 0, 1, 0), Image.BICUBIC, fillcolor=tuple(int(v) for v in np.median(np.asarray(pic), axis=(0, 1))))


def straight(pic, down, k):
    """When it's due, read from the top line after standing it up straight. "" if it can't be read."""
    line = pic.crop((0, max(0, int((down - 12) * k)), pic.width, min(pic.height, int((down + 11) * k)))).convert("RGB")
    line = line.resize((line.width * 4, line.height * 4), Image.LANCZOS)
    page = Image.new("RGB", (line.width, line.height * 2), tuple(int(v) for v in np.median(np.asarray(line), axis=(0, 1))))
    page.paste(upright(line), (0, line.height // 2))
    for scale in (1, .75):
        for l in c.ocr(page if scale == 1 else page.resize((int(page.width * scale), int(page.height * scale)), Image.LANCZOS), scale=1, invert=True):
            m = re.search(r"\d\d\s?[:.]\s?\d\d\D{0,2}(1/2)?$", l[2].strip())
            if m and real(clock(m[0])):
                return clock(m[0])
    return ""


def what(way):
    """Whether you're passing it, leaving it or stopping there."""
    way = way.lower()
    return "pass" if "pass" in way else "leave" if "depart" in way else "stop"


def look(grab, box):
    """What the driver's box says right now: see understand()."""
    W, H = box[2] - box[0], box[3] - box[1]
    k = H / 1080
    pic = lens.see(grab, box, "driver", [int(v) for v in lens.usual("driver", W, H)])
    best = None
    for scale in (3, 2, 4):                             # what one sharpness misses, another often sees
        got = understand(c.ocr(pic, scale=scale, invert=True), k)
        if not best or got and not best.get("name"):
            best = got if got or best is None else best
        elif got and got["name"] == best["name"]:
            best = {**best, **{f: v for f, v in got.items() if best[f] in (None, "") or f == "then" and v and not best[f][2]}}
        if best and best["miles"] is not None and best["then"] and best["then"][2]:
            break
    if best:
        best["due"] = straight(pic, best["at"], k) or best["due"]
    return best


class Driver(threading.Thread):
    """Follows the driver's box while driver mode is on."""
    GONE = 4                            # seconds without the box before it's forgotten

    def __init__(self, stop, grabber, game_box, settings, note, clock=time.monotonic, today=datetime.now):
        super().__init__(daemon=True)
        self.stop, self.grabber, self.game_box, self.settings, self.note = stop, grabber, game_box, settings, note
        self.clock, self.today = clock, today
        self.seen, self.next, self.box, self.open, self.ahead = -99.0, {}, None, -99.0, 0
        self.near = self.looking = False                # looking: reading it now, which is slow on some computers
        self.missed = 0                                 # looks in a row that didn't find it

    @property
    def on(self):
        return self.settings["mode"] == "Driver"

    def _here(self):
        t = self.today()
        return t.hour * 3600 + t.minute * 60 + t.second

    def take(self, got, box):
        """What was just seen: see understand()."""
        now = self.clock()
        self.box, self.open = box, now
        if got:
            self.seen, self.missed = now, 0
            if got["name"] != self.next.get("name"):
                self.near, self.next = False, {}
            elif got["way"] and what(got["way"]) != what(self.next["way"]):
                self.next = {}                          # you've got there, so none of the old times count
            # one it can't read shouldn't make the card jump about, so keep the last
            keep = {k: self.next.get(k) for k in ("miles", "then", "platform", "way", "due") if got[k] in (None, "")}
            self.next = {**got, **{k: v for k, v in keep.items() if v is not None}}
            if got["now"]:                              # the game's clock against this computer's
                self.ahead = seconds(got["now"]) - self._here()
            if got["miles"] is not None:
                far = self.settings["driver_near"]      # a little slack, so it can't flicker at the edge
                self.near = got["miles"] <= far + (.02 if self.near else .0001)
        else:
            self.missed += 1
            if self.missed > 1 and now - self.seen > self.GONE:
                self.near, self.next = False, {}

    def left(self):
        """Seconds until it's due by the game's clock, below zero when late. None if that makes no sense."""
        if not self.next.get("due"):
            return None
        s = (seconds(self.next["due"]) - self._here() - self.ahead + 43200) % 86400 - 43200
        return s if abs(s) < 1800 else None

    def says(self):
        """None when the ordinary panel should show, "hide", or what to put on the card."""
        if not self.on or not self.looking and self.clock() - self.open > self.GONE:
            return None                                 # not in driver mode, or the game can't be seen
        s, n = self.settings, self.next
        doing = what(n.get("way") or "")
        passing = doing == "pass"
        if not n or not self.near or passing and not s["driver_pass"]:
            return "hide"
        return {"name": n["name"], "passing": passing, "here": n["here"], "leaving": doing == "leave", "platform": n["platform"] if s["driver_platform"] else "", "miles": n["miles"],
                "due": n["due"] if s["driver_time"] else "", "left": self.left() if s["driver_time"] else None,
                "then": n["then"] if s["driver_then"] else None,
                "part": None if n["miles"] is None else round(min(1, max(0, 1 - n["miles"] / s["driver_near"])), 2)}

    def run(self):
        grab = self.grabber()
        while not self.stop.is_set():
            try:
                box = self.game_box() if self.on else None
                if box:
                    self.box, self.looking = box, True
                    try:
                        self.take(look(grab, box), box)
                    finally:
                        self.looking = False
            except Exception:
                self.note(traceback.format_exc())
            far = self.next.get("miles")                # no hurry while it's a long way off
            self.stop.wait(1.5 if far is None or far > self.settings["driver_near"] + .3 else .7)


class Chime:
    """What plays when the card comes up: ours, or a sound of your own."""
    KINDS, BIGGEST, LONGEST = (".wav", ".mp3"), 20, 15      # megabytes, seconds

    def __init__(self, root, settings, folder=DATA):
        self.root, self.settings, self.folder, self.stop = root, settings, Path(folder), None

    def mine(self):
        """Your own sound, or None."""
        name = self.settings["driver_tune"]
        file = self.folder / f"driver_sound{Path(name).suffix.lower()}"
        return file if name and file.exists() else None

    def play(self):
        self.hush()
        good = any(system.tune(f) for f in (self.mine(), sound("near.wav")) if f)
        self.stop = self.root.after(self.LONGEST * 1000, self.hush)     # a whole song would go on past the station
        return good

    def hush(self):
        if self.stop:
            self.root.after_cancel(self.stop)
            self.stop = None
        system.tune()

    def use(self, path):
        """Keep a copy of this sound and use it. Returns what went wrong, or ""."""
        path = Path(path)
        kind = path.suffix.lower()
        if kind not in self.KINDS:
            return "It has to be a .wav or .mp3 file"
        self.hush()
        try:
            if path.stat().st_size > self.BIGGEST << 20:
                return f"That's too big. {self.BIGGEST} MB at most"
            trial = self.folder / f"driver_trial{kind}"
            shutil.copyfile(path, trial)
            good = system.tune(trial, aloud=False)
            system.tune()
            if not good:
                trial.unlink()
                return "That file can't be played"
            trial.replace(self.folder / f"driver_sound{kind}")
        except OSError:
            return "Couldn't open that file"
        self.settings.set("driver_tune", path.name)
        return ""

    def ours(self):
        self.hush()
        self.settings.set("driver_tune", "")
        for kind in self.KINDS:
            (self.folder / f"driver_sound{kind}").unlink(missing_ok=True)


WIDTH, CLEAR = 340, (1, 2, 3)
BACK, LINE, INK, SOFT, FAINT = (20, 22, 30), (44, 48, 62), (244, 246, 250), (168, 175, 192), (112, 119, 138)
STOP, PASS, HERE, LATE = (255, 178, 56), (96, 165, 250), (74, 208, 137), (255, 122, 128)


def far(m):
    return "" if m is None else f"{m:.2f} mi" if m < 10 else f"{m:.0f} mi"


def fits(text, face, size, width):
    """The font for this, smaller if it wouldn't fit."""
    while size > 8 and font(face, size).getlength(text) > width:
        size -= 1
    return font(face, size)


def card(n, k=1.0):
    """(picture, {what can be clicked: where}). k: how big to draw it."""
    z, foot = k * 3, bool(n["then"])
    tall = 128 + 30 * foot
    W, H = round(WIDTH * z), round(tall * z)
    img = Image.new("RGB", (W, H), BACK)
    d, ink = ImageDraw.Draw(img), PASS if n["passing"] else HERE if n["here"] else STOP
    p = lambda *v: tuple(x * z for x in v)
    text = lambda x, y, s, f, fill, side="l": d.text(p(x, y), s, font=f, fill=fill, anchor=side + "m")
    d.rectangle(p(0, 0, 5, tall), fill=ink)
    text(20, 19, "PASSING" if n["passing"] else "AT THE PLATFORM" if n["here"] else "LEAVING" if n["leaving"] else "NEXT STOP", font("semi", 11 * z), ink)
    hot = {}
    for name, sign, x in (("mode", "\ue8ab", WIDTH - 44), ("settings", "\ue713", WIDTH - 19)):
        glyph(d, p(x, 19), sign, 12 * z, FAINT, BACK)
        hot[name] = tuple(int(v * k) for v in (x - 12, 6, x + 12, 32))
    away = "" if n["here"] else far(n["miles"])
    big = font("semi", 19 * z)
    text(WIDTH - 16, 47, away, big, INK, "r")
    text(20, 47, n["name"], fits(n["name"], "semi", 19 * z, (WIDTH - 50) * z - big.getlength(away)), INK)
    # when, and which platform
    x, small = 20, font("text", 13 * z)
    if n["platform"]:
        label = f"Platform {n['platform']}"
        w = small.getlength(label) / z + 16
        d.rounded_rectangle(p(x, 62, x + w, 82), 6 * z, fill=LINE)
        text(x + 8, 72, label, small, INK)
        x += w + 10
    if n["due"]:
        text(x, 72, ("Leaves " if n["leaving"] else "Due ") + n["due"], small, SOFT)
    if n["left"] is not None:
        s = int(abs(n["left"]))
        text(WIDTH - 16, 72, f"{s // 60}:{s % 60:02d} " + ("late" if n["left"] < 0 else "to go"), font("semi", 13 * z), LATE if n["left"] < 0 else SOFT, "r")
    # the line to the station, with the train on it
    l, r, y = 26, WIDTH - 24, 104
    d.rounded_rectangle(p(l, y - 2, r, y + 2), 2 * z, fill=LINE)
    if n["part"] is not None:
        at = l + (r - l - 14) * n["part"]
        d.rounded_rectangle(p(l, y - 2, at + 1, y + 2), 2 * z, fill=ink)
        d.ellipse(p(at - 7, y - 7, at + 7, y + 7), fill=INK)
        d.ellipse(p(at - 4, y - 4, at + 4, y + 4), fill=ink)
    d.ellipse(p(r - 6, y - 6, r + 6, y + 6), fill=BACK, outline=ink, width=round(2.5 * z))
    if foot:
        name, platform, due = n["then"]
        d.line(p(16, 126, WIDTH - 16, 126), fill=LINE, width=max(1, round(z)))
        end = " \u00b7 ".join(x for x in (f"P{platform}" if platform else "", due) if x)
        text(WIDTH - 16, 142, end, font("text", 12 * z), SOFT, "r")
        said = "Then it leaves" if name == n["name"] else f"Then {name}"
        text(20, 142, said, fits(said, "text", 12 * z, (WIDTH - 110) * z), SOFT)
    out = img.resize((round(W / 3), round(H / 3)), Image.LANCZOS)
    # cut out with hard edges: see-through needs the exact clear colour, not a blend with it
    mask = Image.new("L", (W, H))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), 12 * z, fill=255)
    solid = Image.new("RGB", out.size, CLEAR)
    solid.paste(out, mask=mask.resize(out.size, Image.LANCZOS).point(lambda v: 255 if v > 127 else 0))
    return solid, hot

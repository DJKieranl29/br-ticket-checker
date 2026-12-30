"""Reads a ticket, the schedule and the validity panel, and decides if the ticket is OK.

Only looks at pixels. It never touches the Roblox process, clicks or types.
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from rapidfuzz import fuzz

import system
from paths import DATA
from stations import look, norm, stations

VALID, INVALID, CHECK = "VALID", "INVALID", "CHECK"
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
_pool = ThreadPoolExecutor(4)


def warm_up():
    """Start every reader now, so the first ticket isn't the slow one."""
    blank = Image.new("L", (200, 60), 255)
    list(_pool.map(lambda _: ocr(blank), range(12)))


# ---------- text reading ----------
def ocr(img, scale=3, invert=False, gap=999):
    """Return [(x, y_centre, text, (l, t, r, b))] in the image's own pixels."""
    scale = min(scale, system.FINEST)
    g = ImageOps.grayscale(img)
    if invert:
        g = ImageOps.invert(g)
    g = ImageOps.autocontrast(g.resize((g.width * scale, g.height * scale), Image.LANCZOS))
    out = []
    for words in system.read_lines(g):
        seg = []
        for i, word in enumerate(words):
            seg.append(word)
            if i + 1 < len(words) and words[i + 1][1] - word[3] < gap * scale:
                continue
            l, t = min(w[1] for w in seg) / scale, min(w[2] for w in seg) / scale
            r, b = max(w[3] for w in seg) / scale, max(w[4] for w in seg) / scale
            out.append((l, (t + b) / 2, " ".join(w[0] for w in seg), (int(l), int(t), int(r), int(b))))
            seg = []
    return sorted(out, key=lambda x: x[1])


def crisp(img):
    """Sharpen tiny dark-on-light text, which otherwise reads R as P or A."""
    g = ImageOps.autocontrast(ImageOps.grayscale(img))
    return g.filter(ImageFilter.UnsharpMask(1.2, 180, 0))


def same(a, b, need=85):
    a, b = look(a), look(b)
    return bool(a and b) and fuzz.ratio(a, b) >= need


# ---------- ticket ----------
def proper_kind(kind):
    """Finish off a "Return" or "Single" that was cut short or misread, as in "Anytime Day Retur", and put right
    an "Off-Peak" with a letter wrong, as in "OHf-Peak"."""
    words = re.sub(r"(?i)\bO\w{1,3}[^\w\s]?\s?Peak\b", "Off-Peak", kind).split()
    for i, w in enumerate(words[1:], 1):
        for full in ("Return", "Single"):
            if len(norm(w)) > 1 and norm(w) != full.lower() and (
                    full.lower().startswith(norm(w)) or fuzz.ratio(norm(w), full.lower()) >= 72):
                words[i] = full
    return " ".join(words)


@dataclass
class Ticket:
    kind: str = ""
    origin: str = ""
    dest: str = ""
    day: date | None = None
    first: bool | None = None
    more: dict = field(default_factory=dict)    # second readings: {"From": [...], "To": [...]}
    other_day: date | None = None       # the date in the phone ticket's header
    raw: str = field(default="", repr=False)
    dated: str = ""                     # "on": that date only. "until": up to and including it. "": couldn't tell
    codes: tuple = ()                   # the phone ticket's station codes, from and to
    names: tuple = field(default=(), repr=False)    # as read, before the codes corrected them
    joined: list = field(default_factory=list, repr=False)  # both names, when they ran into each other
    popup: tuple = field(default=(), repr=False)    # middle of a smartcard popup's title
    discount: str = ""                  # Fourthcard named on the ticket
    card: str = ""                      # Fourthcard actually shown
    card_until: date | None = None

    def __post_init__(self):
        self.kind = proper_kind(self.kind)

    @property
    def is_return(self):
        return "return" in self.kind.lower()


def _thin(img, n):
    """Offset and colour channels of the middle of the screen, every nth pixel."""
    W, H = img.size
    ox, oy, x1, y1 = int(W * .12), int(H * .12), int(W * .88), int(H * .93)
    w, h = (x1 - ox) // n, (y1 - oy) // n
    small = img.resize((w, h), Image.NEAREST, box=(ox, oy, ox + w * n, oy + h * n))
    return ox, oy, *(np.asarray(ch).astype(np.uint16) for ch in small.split())


def _edges(bright, x0, y0, x1, y1, k):
    """Follow a card out to its real sides, if stopping where its commonest colour does would cut one off."""
    if x1 - x0 >= 286 * k:
        return x0, x1
    full = bright[y0:y1].mean(0) > .6
    a, b = x0, x1
    while a > 0 and full[a - 1] and b - a <= 312 * k:
        a -= 1
    while b < len(full) and full[b] and b - a <= 312 * k:
        b += 1
    return (a, b) if 286 * k <= b - a <= 312 * k else (x0, x1)       # anything else isn't one card


def find_cards(img):
    """Boxes of the flat, bright cards (ticket, Fourthcard) over the dimmed game."""
    W, H = img.size
    k = H / 1080
    N = 4                           # every fourth pixel is plenty for finding cards
    ox, oy, r, g, b = _thin(img, N)
    dim = np.maximum(np.maximum(r, g), b) < 190
    plenty = (9000 if ui == 1 else 6000) * k * k / N ** 2       # resizing blurs a card's stripes into more colours
    boxes = []
    for shift in (0, 8):            # twice, so a colour on a step edge isn't split
        q = ((r + shift) >> 4 << 10) | ((g + shift) >> 4 << 5) | ((b + shift) >> 4)
        q[dim] = 0
        counts = np.bincount(q.ravel(), minlength=1)
        counts[0] = 0
        for v in np.where(counts > plenty)[0]:
            m = q == v
            rows = np.where(m.sum(1) > 90 * k / N)[0]
            if not len(rows):
                continue
            cols = np.where(m[rows].sum(0) > 25 * k / N)[0]
            if not len(cols):
                continue
            left, right = _edges(~dim, cols[0], rows[0], cols[-1] + 1, rows[-1] + 1, k / N)
            x0, y0, x1, y1 = left * N, rows[0] * N, right * N, (rows[-1] + 1) * N
            if 200 * k < x1 - x0 < 480 * k and 120 * k < y1 - y0 < 560 * k:
                boxes.append([int(x0 + ox), int(y0 + oy), int(x1 + ox), int(y1 + oy)])
    out = []
    for b in sorted(boxes, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])):
        # cards can overlap; only drop a box that is mostly inside one we already have
        size = (b[2] - b[0]) * (b[3] - b[1])
        if not any(max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1]))
                   > size * .6 for o in out):
            out.append(b)
    return [tuple(b) for b in sorted(out)]


def ticket_prompt(img):
    """True when Accept Ticket (green) or Reject Ticket (red) is showing."""
    return is_prompt(img.crop(prompt_box(*img.size)))


def prompt_box(W, H):
    k = H / 1080                        # from the middle, however wide the screen is
    return int(W / 2 - 38.4 * k), int(H * .955), int(W / 2 + 153.6 * k), int(H * .995)


def is_rejecting(button):
    """True once an error has been picked and the button has turned red."""
    a = np.asarray(button).astype(int)
    return bool((a[..., 0] - a[..., 1]).mean() > 40)


def is_prompt(button):
    a = np.asarray(button).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]       # loose enough for the hovered and pressed shades
    green = (g > 150) & (g - r > 60) & (g - b > 60) & (r > 50) & (b > 50)
    red = (r > 170) & (r - g > 60) & (abs(g - b) < 35) & (g > 60)
    return bool(max(green.mean(), red.mean()) > .3)


def word_date(s):
    m = re.search(r"(\d{1,2})\W*([A-Za-z]{3})[A-Za-z]*\W*(20\d\d|\d\d)(?!\d)", s)
    if not m or m[2].upper() not in MONTHS:
        return None
    y = int(m[3])
    try:
        return date(y if y > 99 else 2000 + y, MONTHS.index(m[2].upper()) + 1, int(m[1]))
    except ValueError:
        return None


def _below(lines, label, k):
    """Value printed under a label, lined up with its left or right edge."""
    for l in lines:
        if same(l[2], label, 80):
            for v in lines:
                if 7 * k < v[1] - l[1] < 24 * k and (
                        abs(v[3][0] - l[3][0]) < 9 * k or abs(v[3][2] - l[3][2]) < 9 * k):
                    return v[2]
    return ""


class Codes:
    """Learns which station each three-letter code on phone tickets is, for when a name can't be read."""

    def __init__(self, path=Path(os.environ.get("BR_CODES") or DATA / "station_codes.json")):
        self.path = path
        try:
            self.seen = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.seen = {}              # code: {spelling: tickets}
        self.known = {code: name for code in self.seen if (name := self._best(code))}

    def _best(self, code):
        """The spelling to trust, once two tickets agree on the station."""
        seen = self.seen[code]
        alike = lambda n: [m for m in seen if same(n, m, 85)]
        group = alike(max(seen, key=lambda n: sum(seen[m] for m in alike(n))))
        return max(group, key=seen.get) if sum(seen[m] for m in group) > 1 else ""

    def learn(self, t):
        """Note a ticket's codes, going by what was read and not by our own corrections. Returns any news."""
        new = []
        for code, name, part in zip(t.codes, t.names or (t.origin, t.dest), ("From", "To")):
            # of the readings we have, take one that looks like a proper name
            name = next((n for n in (name, *t.more.get(part, ())) if re.fullmatch(r"[A-Za-z][A-Za-z '&,.()-]+", n)
                         and len(norm(n)) > 2 and not re.search(r"(?i)q(?!u)", n)), "")
            if not name:
                continue
            seen = self.seen.setdefault(code, {})
            seen[name] = seen.get(name, 0) + 1
            best = self._best(code)
            if best and best != self.known.get(code):
                self.known[code] = best
                new.append(f"{code} is {best}")
        if t.codes:
            part = self.path.with_suffix(".part")
            try:
                part.write_text(json.dumps(self.seen, indent=1), encoding="utf-8")
                part.replace(self.path)
            except OSError:
                pass                                    # briefly locked: the next one saves it
        return new

    def fix(self, t):
        """Use the codes to pull apart names that ran together, and to correct misread ones."""
        known = {**self.known, **stations.codes}
        a, b = (*(known.get(c, "") for c in t.codes), "", "")[:2]
        for text in t.joined:
            if a and not t.dest:                        # what's left after the first name is the second
                cut = max(range(3, len(text) + 1), key=lambda i: fuzz.ratio(look(text[:i]), look(a)))
                if fuzz.ratio(look(text[:cut]), look(a)) >= 80:
                    t.dest = text[cut:].strip(" ,-")
                    t.dest = t.dest[:1].upper() + t.dest[1:]
            if b and not t.origin:
                cut = max(range(0, len(text) - 2), key=lambda i: fuzz.ratio(look(text[i:]), look(b)))
                if fuzz.ratio(look(text[cut:]), look(b)) >= 80:
                    t.origin = text[:cut].strip(" ,-")
        t.names = (t.origin, t.dest)
        for part, field_, name in (("From", "origin", a), ("To", "dest", b)):
            read = getattr(t, field_)
            # a name that clearly says some other station we know beats a possibly misread code
            other = read and any(n != name and same(read, n, 92) for n in known.values())
            if name and not other and read != name:
                if read:
                    t.more.setdefault(part, []).append(read)
                setattr(t, field_, name)


codes = Codes()


def proper_names(t):
    """Put misread station names right. False if one still isn't a station we know."""
    good = True
    for part, field_ in (("From", "origin"), ("To", "dest")):
        read = getattr(t, field_)
        name = stations.name(read) or stations.find([read, *t.more.get(part, [])])[0]
        if name and name != read:
            if read:
                t.more.setdefault(part, []).append(read)
            setattr(t, field_, name)
        good = good and bool(name)
    return good or not stations.codes


def dated(text):
    """What the words beside a ticket's date mean: "on" that date only, "until" it, or "" if unreadable."""
    if fuzz.partial_ratio("until", norm(text)) >= 80:
        return "until"
    return "on" if same(text, "VALID ON", 80) or fuzz.partial_ratio("dateoftravel", norm(text)) >= 75 else ""


def paper_label(crop, k):
    """The tiny words above a paper ticket's date."""
    return dated(" ".join(l[2] for l in ocr(crop.crop((int(170 * k), int(27 * k), crop.width, int(43 * k))), scale=4)))


def parse_paper(lines, k):
    # the header can also hold a small "Return" on the right: the type is on the left
    t = Ticket(kind=min((l for l in lines if l[1] < 26 * k), default=(0, 0, ""))[2])
    class_y = next((l[1] for l in lines if re.search(r"(?i)\b(standard|first)\s+class", l[2])), None)
    for _, y, s, _ in lines:
        if class_y and 8 * k < y - class_y < 26 * k and re.fullmatch(r"[A-Za-z0-9&\- ]+", s) \
                and "refund" not in s.lower() and "exchang" not in s.lower():
            t.discount = s          # Fourthcard name printed under the class
        if m := re.match(r"(?i)from\s+(.+)", s):
            t.origin = m[1]
        elif m := re.match(r"(?i)t[o0]\s+(.+)", s):
            t.dest = m[1]
        t.day = t.day or word_date(s)
        if re.search(r"(?i)\bstandard\b", s):
            t.first = False
        elif re.search(r"(?i)\bfirst\b", s):
            t.first = True
    return t


def parse_phone(lines, width, k):
    t = Ticket(kind=_below(lines, "TICKET TYPE", k), discount=_below(lines, "FOURTHCARD", k))
    on, until = _below(lines, "VALID ON", k), _below(lines, "VALID UNTIL", k)
    t.day, t.dated = word_date(until or on), "until" if until else "on" if on else ""
    t.other_day = next((d for l in lines if l[1] < 40 * k and (d := word_date(l[2]))), None)
    t.codes = next((m.groups() for l in lines if l[1] < 40 * k and l[3][2] > width - 25 * k
                    and (m := re.search(r"\b([A-Z]{3})\s*[-\u2013\u2014]\s*([A-Z]{3})$", l[2].strip()))), ())
    for x, y, s, (l, _, r, _) in lines:
        if 48 * k < y < 70 * k:
            if l < 25 * k and r > width - 25 * k:
                t.joined.append(s.title())              # long names run into each other
            elif l < 25 * k:
                t.origin = s.title()
            elif r > width - 25 * k:
                t.dest = s.title()
    # first class phone tickets say "... 1st" in the ticket type; standard ones say nothing
    if t.kind:
        t.first = bool(re.search(r"(?i)\b(first|[1il]st)\b", t.kind))
    if not t.day and not t.is_return:
        t.day, t.dated = t.other_day, "on"      # Advance tickets lay this out differently
    t.raw = " / ".join(l[2] for l in lines)
    return t


def _hint(img):
    """The small instruction text just above the buttons."""
    W, H = img.size
    k = H / 1080
    hint = img.crop((int(W / 2 - 185 * k), int(H - 78 * k), int(W / 2 + 185 * k), int(H - 44 * k)))
    return norm(" ".join(l[2] for l in ocr(hint, invert=True)))


def smartcard_waiting(img):
    """True when the game says 'Tap on a smartcard to scan it'."""
    return "smartcard" in _hint(img)


def no_ticket(img):
    """True when the game says 'Passenger does not have a ticket'."""
    text = _hint(img)
    return "nothaveaticket" in text or "kickpassenger" in text


def read_smartcard(img):
    """Read the dark 'Ticket Details' popup, wherever it is, or return None."""
    W, H = img.size
    k = H / 1080
    x0, y0 = int(W * .15), int(H * .2)
    mid = img.crop((x0, y0, int(W * .85), int(H * .9)))
    title = next((l for l in ocr(mid, scale=1, invert=True, gap=40 * k) if "ticketdetails" in norm(l[2])), None)
    if not title:
        return None
    cx, cy = x0 + (title[3][0] + title[3][2]) / 2, y0 + title[1]
    return read_popup(img, cx, cy)


def read_popup(img, cx, cy):
    """Read the details popup, given the middle of its title."""
    k = img.height / 1080
    crop = img.crop((int(cx - 148 * k), int(cy + 8 * k), int(cx + 148 * k), int(cy + 122 * k)))
    lines = ocr(crop, invert=True, gap=9 * k)
    left = [l for l in lines if l[0] < 40 * k]
    right = [l for l in lines if 70 * k < l[0]]

    def val(label):
        for a in left:
            if same(a[2], label, 75):
                return " ".join(b[2] for b in sorted(right) if abs(b[1] - a[1]) < 8 * k)
        return ""

    t = Ticket(popup=(cx, cy), kind=val("Ticket Type"), origin=val("From"), dest=val("To"), discount=val("Fourthcard"))
    if norm(t.discount) in ("none", "na"):
        t.discount = ""
    days = _uk_dates(val("Travel Date") or " ".join(b[2] for b in right))
    t.day, t.dated = days[0] if days else None, "on"            # it says "Travel Date"
    cls = val("Class").lower()
    t.first = True if "first" in cls else False if "standard" in cls else None
    return t


def _sharper_names(t, lines, width, k):
    """Prefer the sharpened station names, keeping the others as second readings."""
    for l in lines:
        name = l[2].title()
        if len(norm(name)) < 3:
            continue
        if l[0] - 12 < 25 * k and l[3][2] - 12 > width - 25 * k:
            t.joined.insert(0, name)
        elif l[0] - 12 < 25 * k:
            t.more.setdefault("From", []).append(t.origin)
            t.origin = name
        elif l[3][2] - 12 > width - 25 * k:
            t.more.setdefault("To", []).append(t.dest)
            t.dest = name


HIDDEN = "?"        # a Fourthcard whose title is covered up


def read_fourthcard(lines, k):
    """(name, expiry) of a Fourthcard, ("", None) if this isn't one.

    Another card may cover part of it, so the title can be cut short.
    """
    tops = [l[2] for l in lines if l[1] < 45 * k and len(norm(l[2])) > 3]
    named = next((s for s in tops if "fourt" in norm(s)), "")
    issued = any(same(l[2], "ISSUED", 80) for l in lines)
    if not named and not issued:
        return "", None
    until = word_date(_below(lines, "VALID UNTIL", k))
    if named:
        name = re.split(r"(?i)\s*fourt", named)[0].strip()
    else:                                   # cut off before the word Fourthcard
        name = tops[0] + "..." if tops else ""
        if fuzz.partial_ratio(norm(name), "fourthcard") >= 80:
            name = ""                       # only the tail of "Fourthcard" is showing
    return name.title() or HIDDEN, until


class Colours:
    """Each Fourthcard has its own colour. Learns new ones, so a covered title doesn't matter."""

    def __init__(self, path=DATA / "card_colours.json"):
        self.path, self.seen = path, {}
        try:
            self.known = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.known = {}

    @staticmethod
    def of(card):
        """The card's main colour."""
        a = np.asarray(card)[::2, ::2].reshape(-1, 3).astype(int)
        q = (a[:, 0] >> 3 << 10) | (a[:, 1] >> 3 << 5) | (a[:, 2] >> 3)
        return a[q == np.bincount(q).argmax()].mean(0)

    def name(self, colour):
        far = {n: np.abs(np.array(v) - colour).max() for n, v in self.known.items()}
        best = min(far, key=far.get, default=None)
        return best if best and far[best] <= 14 else ""

    def learn(self, name, colour):
        """Remember a colour once two passengers' cards with a clearly read title agree on it."""
        if self.name(colour) or any(same(name, n, 80) for n in self.known):
            return False
        old = self.seen.get(name)
        self.seen[name] = colour
        if old is None or np.abs(old - colour).max() > 8:
            return False
        self.known[name] = [int(round(v)) for v in colour]
        self.path.write_text(json.dumps(self.known, indent=2), encoding="utf-8")
        return True


colours = Colours()


def glimpse(img):
    """Name of a Fourthcard that is mostly hidden behind another card, or ""."""
    k = img.height / 1080
    _, _, r, g, b = _thin(img, 4)
    best, most = "", 700 * k * k                    # about an eighth of a card
    for name, (cr, cg, cb) in colours.known.items():
        n = ((abs(r.astype(int) - cr) < 9) & (abs(g.astype(int) - cg) < 9) & (abs(b.astype(int) - cb) < 9)).sum()
        if n > most:
            best, most = name, n
    return best


def card_matches(shown, wanted):
    """True / False, or None when too much of the title is covered to say."""
    if shown == HIDDEN:
        return None
    if shown.endswith("..."):
        part, full = look(shown), look(wanted + "fourthcard")
        if full.startswith(part) or fuzz.ratio(part, full[:len(part)]) >= 85:
            return True if len(part) >= len(look(wanted)) else None
        return False
    return same(shown, wanted, 80)


def read_ticket(img, boxes, memo=None):
    """Ticket built from every card on screen, or None if none is a ticket.

    memo keeps the Fourthcard once read, as a smartcard's popup can cover it.
    """
    k = img.height / 1080
    ticket, card, until = None, "", None
    for b in boxes:
        crop = img.crop(b)
        lines = ocr(crop, gap=16 * k)
        text = " ".join(l[2] for l in lines)
        light = None
        if not any(same(l[2], "TICKET TYPE", 80) for l in lines) or "fourth" in norm(
                " ".join(l[2] for l in lines if l[1] < 45 * k)):
            light = ocr(crop, scale=2, invert=True, gap=16 * k)
        title, exp = read_fourthcard(lines + (light or []), k) if light is not None else ("", None)
        by_colour = colours.name(Colours.of(crop))
        if by_colour and not any(same(title, n, 95) for n in colours.known):
            title, exp = by_colour, exp or next(
                (d for l in lines + (light or []) if (d := word_date(l[2]))), None)
        if title:
            card, until = title, exp
        elif any(same(l[2], "TICKET TYPE", 80) for l in lines):
            ticket = parse_phone(lines, crop.width, k)
            # the station names are tiny here, so read them again sharpened
            names = crisp(crop.crop((0, int(48 * k), crop.width, int(70 * k))))
            for scale in (4, 3):
                _sharper_names(ticket, ocr(ImageOps.expand(names, 12, 255), scale=scale, gap=16 * k), crop.width, k)
            codes.fix(ticket)
        elif re.search(r"(?im)\bfrom\s+\w", text):
            ticket = parse_paper(ocr(crop), k)
            if not (ticket.day and ticket.origin and ticket.dest):
                again = parse_paper(ocr(crisp(crop)) or [(0, 0, "", None)], k)
                for part in ("day", "origin", "dest"):
                    setattr(ticket, part, getattr(ticket, part) or getattr(again, part))
            ticket.dated = paper_label(crop, k) or paper_label(crisp(crop), k)
    if ticket is None and smartcard_waiting(img):
        ticket = read_smartcard(img)
    if ticket:
        proper_names(ticket)
    if memo is not None:
        if not card or card == HIDDEN or card.endswith("..."):
            card = memo.get("card") or card     # keep the title from before it was covered
        until = until or memo.get("until")
        memo.update(card=card, until=until)
    if ticket:
        if ticket.discount and not card:
            card = glimpse(img)
        ticket.card, ticket.card_until = card, until
    return ticket


# ---------- quick reading: only the parts that matter, all at once ----------
def _light_text(img):
    """True when the writing is lighter than its background."""
    a = np.asarray(img.convert("L")).astype(int)
    bg = np.median(a)
    return bool((a > bg + 40).sum() > (a < bg - 40).sum())


def _strip(img, top, bottom, scale, gap):
    part = img.crop((0, int(top), img.width, int(bottom)))
    return [(x, y + int(top), s, (r[0], r[1] + int(top), r[2], r[3] + int(top)))
            for x, y, s, r in ocr(part, scale=scale, invert=_light_text(part), gap=gap)]


def find_smartcard(img):
    """(left, top) of a smartcard, from the blue band along its bottom edge."""
    W, H = img.size
    k = H / 1080
    ox, oy, r, g, b = _thin(img, 3)
    m = (b > 225) & (g > 130) & (g < 175) & (r < 95)
    rows = np.where(m.sum(1) > 30 * k)[0]
    if len(rows) < 4 * k:
        return None
    cols = np.where(m[rows].sum(0) > 2)[0]
    return int(cols[0] * 3 + ox), int(rows[-1] * 3 + oy - 185 * k)


def _popup_near(img, card):
    k = img.height / 1080
    x, y = card
    near = img.crop((x, int(y - 10 * k), int(x + 540 * k), int(y + 225 * k)))
    title = next((l for l in ocr(near, scale=1, invert=True, gap=40 * k) if "ticketdetails" in norm(l[2])), None)
    if title:
        return x + (title[3][0] + title[3][2]) / 2, int(y - 10 * k) + title[1]
    return None


def read_quick(img, boxes, memo):
    """(ticket, rules, complete). When complete is False, use read_ticket instead."""
    k = img.height / 1080
    rules = _pool.submit(read_rules, img)
    phone = paper = card = None
    for b in boxes:
        w, h, crop = (b[2] - b[0]) / k, (b[3] - b[1]) / k, img.crop(b)
        if 286 < w < 312 and 355 < h < 395 and not phone:
            names = ImageOps.expand(crisp(crop.crop((0, int(48 * k), crop.width, int(70 * k)))), 12, 255)
            phone = (crop, _pool.submit(ocr, crop.crop((0, 0, crop.width, int(190 * k))), 2, False, 16 * k),
                     _pool.submit(ocr, names, 3, False, 16 * k))
        elif 286 < w < 312 and 155 < h < 190 and not paper:
            paper = _pool.submit(ocr, crop, 3)
            label = _pool.submit(paper_label, crop, k)
        elif 264 < w < 286 and 330 < h < 362 and not card:
            card = (_pool.submit(_strip, crop, 0, 44 * k, 2, 16 * k), Colours.of(crop),
                    _pool.submit(_strip, crop, 142 * k, 186 * k, 3, 16 * k))
        elif not card and colours.name(tint := Colours.of(crop)):
            # part of a Fourthcard: another card is over the top or side of it
            card = (_pool.submit(list), tint, _pool.submit(_strip, crop, 0, crop.height, 2, 16 * k))
        else:
            return None, rules.result(), False
    smart = None if phone or paper else find_smartcard(img)
    popup = _pool.submit(_popup_near, img, smart) if smart else None

    t = None
    if phone:
        lines = phone[1].result()
        t = parse_phone(lines, phone[0].width, k) if any(same(l[2], "TICKET TYPE", 80) for l in lines) else None
        if t:
            _sharper_names(t, phone[2].result(), phone[0].width, k)
            codes.fix(t)
    elif paper:
        lines = paper.result()
        t = parse_paper(lines, k) if lines else None
        if t:
            t.dated = label.result()
    elif popup and (at := popup.result()):
        t = read_popup(img, *at)
    known = not t or proper_names(t)
    ok = t is None and smart is not None or bool(known and t and t.kind and t.origin and t.dest and t.day and (t.dated or not t.is_return))

    name, until = memo.get("card", ""), memo.get("until")
    if card:
        seen, exp = read_fourthcard(card[0].result() + card[2].result(), k)
        by_colour = colours.name(card[1])
        if by_colour and (not seen or seen == HIDDEN or seen.endswith("...") or not any(
                same(seen, n, 95) for n in colours.known)):
            seen = by_colour                        # title covered or misread: go by colour
            exp = exp or word_date(_below(card[2].result(), "VALID UNTIL", k)) or next(
                (d for l in card[2].result() if (d := word_date(l[2]))), None)
        memo["title"] = (seen, card[1])
        if not seen or not exp or seen == HIDDEN or seen.endswith("..."):
            ok = ok and bool(name and until)        # fine if it was read before being covered
        else:
            name, until = seen, exp
            memo.update(card=name, until=until)
    if t:
        if t.discount and not name:
            name = glimpse(img)
        t.card, t.card_until = name, until
        t.first = t.first if t.first is not None or not popup else None
    return t, rules.result(), ok


# ---------- validity panel (bottom right) ----------
@dataclass
class Rules:
    today: date | None = None
    returns_until: date | None = None
    allowed: list = field(default_factory=list)
    blocked: list = field(default_factory=list)
    first_area: bool = False            # panel says "First Class area"


def _uk_dates(s):
    out = []
    for d, m, y in re.findall(r"(\d{1,2})/(\d{1,2})/(20\d\d)", s):
        try:
            out.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    return out


def read_rules(img):
    """What's valid today. The box is bigger on some screens, which cuts the start off its writing: then look wider."""
    r, start = _rules(img, 143)
    if r.today and start is not None and start >= 3:
        return r
    wide, start = _rules(img, 185, True)
    return wide if wide.today and start is not None else r


def _rules(img, wide, lined_up=False):
    """(rules, how far in the date starts). lined_up: only what starts level with the date, so no scenery."""
    W, H = img.size
    k = H / 1080
    crop = img.crop((int(W - wide * k), int(H - 300 * k), int(W - 7 * k), int(H - 7 * k)))
    arr = np.asarray(crop).astype(int)
    r, types, dates = Rules(), False, []
    lines = ocr(crop, invert=True)
    start = next((l[3][0] for l in lines if _uk_dates(l[2]) or re.match(r"\d{0,2}/\d{2}/20\d\d", l[2])), None)
    if lined_up and start is not None:
        lines = [l for l in lines if abs(l[3][0] - start) < 12 * k]
    for _, _, s, (l, t, rr, b) in lines:
        ds = _uk_dates(s)
        dates += ds
        if "validity" in s.lower():
            types = True
            continue
        if not types and not re.match(r"(?i)[^\w(]+(Anytime|Off-?Peak|Super|Advance|First Class)", s):
            continue                    # scenery, or the heading is covered by a popup
        name = proper_kind(re.sub(r"^[^A-Za-z]+|[^A-Za-z)]+$", "", s))
        if not name:
            continue
        if re.search(r"(?i)first.*(area|only)", name):
            r.first_area = True
            continue
        px = arr[t:b + 1, l:rr + 1].reshape(-1, 3)
        green = ((px[:, 1] - px[:, 0]) > 50).sum()
        red = ((px[:, 0] - px[:, 1]) > 50).sum()
        (r.blocked if red > green else r.allowed).append(name)
    if len(dates) > 1:
        r.today, r.returns_until = dates[0], dates[-1]
    elif dates and abs((dates[0] - date.today()).days) <= 1:
        r.today = dates[0]
    elif dates:                     # today's date is covered up: only the limit is showing
        r.returns_until = dates[0]
    return r, None if start is None else start / k


# ---------- schedule (bottom left) ----------
ui = 1.0                                # how much bigger the game draws its boxes than on a 1080p screen, for the window's height
px = 1.0                                # our pixels to one of the game's own


def table_area(W, H, place=()):
    """(left, right, bottom) of the timetable in a window this size. `place` is your own correction, if any."""
    if place:
        return place[0] * H, place[1] * H, H - place[2] * H
    k = H / 1080
    if ui != 1:                         # the boxes grow, but the gaps round them don't
        return 8 * px, 8 * px + 201 * k * ui, H - 7 * px
    return 8 * k, 209 * k, H - 7 * k


def table_place(H, area):
    """The other way round: how a correction is kept, so it still fits if the window changes size."""
    l, r, b = area
    return [round(v / H, 5) for v in (l, r, H - b)]


def find_schedule(img):
    """Look for the timetable anywhere on the screen, at any size. (left, right, bottom) or None."""
    W, H = img.size
    # the whole screen, then parts of it, likeliest first: a Mac skips small writing in a big picture
    at = None
    for l, t, r, b in ((0, 0, 1, 1), (0, .6, .3, 1), (0, .3, .5, 1), (.5, .3, 1, 1), (0, 0, .5, .6), (.5, 0, 1, .6)):
        x, y = int(l * W), int(t * H)
        got = _find(img.crop((x, y, int(r * W), int(b * H))), 2, x, y, H)
        at = max((f for f in (at, got) if f), key=lambda f: f[0], default=None)
        if at and at[0]:
            break
    if at is None:
        return None
    # then a closer look at just that part, as places are only rough in a big picture
    l, r, b = at[1]
    w = r - l
    x, y = max(0, int(l - w * .15)), max(0, int(b - w * 1.75))
    part = img.crop((x, y, min(img.width, int(r + w * .15)), min(img.height, int(b + w * .1))))
    near = _find(part, max(2, min(4, round(600 / w))), x, y, img.height)
    return next((f[1] for f in (near, at) if f and f[0]), None)     # no times means it's closed up


def _find(img, scale, dx, dy, H):
    """(how many times are listed, (left, right, bottom)) of the likeliest timetable, or None."""
    lines, best = ocr(img, scale=scale, invert=True, gap=10 * H / 1080), None
    for _, y, s, (l, t, r, b) in lines:
        if not same(s, "Schedule", 80) or r - l < 30:
            continue
        k = (r - l) / 68                            # roughly: the times say exactly
        times = [(x[3][2], x[1]) for x in lines if re.fullmatch(r"\d{2}[:.]\d{2}", x[2])
                 and l + 125 * k < x[3][2] < l + 200 * k and y < x[1] < y + 330 * k]
        if best and len(times) <= best[0]:
            continue
        if times:
            k = (sorted(x for x, _ in times)[len(times) // 2] - l) / 160
        # it sits at the bottom of the game, unless it's too far up for that
        low = H - 7 * k if y + dy > H - 350 * k else dy + max([v for _, v in times] or [y]) + 20 * k
        best = len(times), (dx + l - 36 * k, dx + l + 165 * k, low)
    return best


@dataclass
class Stop:
    name: str
    clean: bool = False                 # sure of it: a station we know, or read before it was crossed out
    reads: set = field(default_factory=set)


class Schedule:
    """Remembers every stop seen: the list scrolls, and stops get crossed out."""

    fix = {}                                # station names you've corrected: how it was read -> what it is

    def __init__(self):
        self.seen = None                    # what the last look found, for the timetable debugger
        self.reset()

    def reset(self):
        self.train, self.rows = "", {}      # rows: minutes past midnight -> Stop
        self.top = self.bottom = self.fits = False
        self.unreadable = set()
        self.links = set()                  # pairs of stops seen directly next to each other
        self.current = None                 # where we are, or the next stop once moving
        self._said = None                   # what the crossed-out stops said last time
        self.settled = True                 # False when it needs a second look to be sure

    @property
    def stops(self):
        return {r.name: t for t, r in self.rows.items()}

    @property
    def complete(self):
        ts = self._times()
        return (self.top and self.bottom and not self.unreadable
                and all(pair in self.links for pair in zip(ts, ts[1:])))

    @staticmethod
    def _row_centres(g, k):
        """Middle of each row, from the writing in the times column."""
        on = (np.asarray(g)[:, int(165 * k):int(198 * k)] > 140).sum(1) >= 2
        edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
        return [(a + b) / 2 for a, b in zip(edges[::2], edges[1::2])
                if 6 * k <= b - a <= 16 * k and (a + b) / 2 > 52 * k]

    @staticmethod
    def _dot(g, k, y):
        """How wide the dot beside a stop is."""
        a = np.asarray(g)[max(0, int(y - 7 * k)):int(y + 8 * k), int(k):int(20 * k)].astype(int)
        if not a.size:
            return 0
        return max((row > a.max() * .6).sum() for row in a[len(a) // 3:len(a) * 2 // 3 + 1])

    @staticmethod
    def _split(lines, k):
        """A long name can run right up to its time and be read as one line: part them."""
        out = []
        for x, y, s, r in lines:
            m = re.fullmatch(r"(.*[A-Za-z.])\s*(\d{2}[:.]\d{2})", s)
            if m and x < 60 * k:
                out += [(x, y, m[1], r), (165 * k, y, m[2], r)]
            else:
                out.append((x, y, s, r))
        return out

    @staticmethod
    def _unstrike(g, k, pick, left=22):
        """Rub out the line through stops already called at."""
        a = np.asarray(g).astype(float).copy()
        x0, x1 = int(left * k), int(min(158 * k, a.shape[1]))
        # rows holding an unbroken bright run longer than any letter
        need, on = int(28 * k) + 1, np.cumsum(np.pad(a[:, x0:x1] > 110, ((0, 0), (1, 0))), axis=1)
        for y in np.where((on[:, need:] - on[:, :-need] == need).any(1))[0]:
            if 2 <= y < a.shape[0] - 2:
                a[y, x0:x1] = pick(a[y - 1, x0:x1], a[y + 1, x0:x1])
        return Image.fromarray(a.clip(0, 255).astype("uint8"))

    @staticmethod
    def _crossed(g, k, y):
        """True for a stop with a line through it."""
        a = np.asarray(g)[max(0, int(y - 8 * k)):int(y + 8 * k), int(22 * k):int(158 * k)] > 110
        need, on = int(28 * k) + 1, np.cumsum(np.pad(a, ((0, 0), (1, 0))), axis=1)
        return bool((on[:, need:] - on[:, :-need] == need).any())

    @classmethod
    def _right(cls, name):
        """The name you've said this is, or the name as read."""
        if not cls.fix:
            return name
        return cls.fix.get(norm(name)) or next((v for k, v in cls.fix.items() if same(k, name, 90)), name)

    def update(self, img, area=None):
        left, right, low = area or table_area(*img.size)
        k = (right - left) / 201
        up = int(low - 325 * k)
        g = ImageOps.grayscale(img.crop((int(left), up, int(right), int(low))))
        self.seen = {"head": False, "rows": [], "missed": []}
        plain = self._split(ocr(g, invert=True), k)
        head = next((l[1] for l in plain if same(l[2], "Schedule", 70) and l[0] < 60 * k), None)
        if head is None:
            return False
        # The box is only as tall as its stops need, and scrolls once it hits full height.
        # So a box shorter than that is showing the whole timetable.
        fits = head > 62 * k
        cut = max(0, int(head - 16 * k))
        if cut:
            g = g.crop((0, cut, g.width, g.height))
            plain = self._split(ocr(g, invert=True), k)     # again, without the view behind it
        train = next((l[2] for l in plain if 26 * k < l[1] < 50 * k and l[0] < 30 * k and len(l[2]) > 4), "")
        if train and self.train and not same(train, self.train, 75):
            self.reset()
        self.train = train or self.train

        # Two ways of rubbing out the line: each gets different letters right.
        struck = [self._split(ocr(self._unstrike(g, k, p), invert=True), k) for p in (np.maximum, np.minimum)]
        times, missed = {}, []
        for x, y, s, _ in plain + struck[0] + struck[1]:
            m = re.search(r"(\d{2})[:.](\d{2})$", s)
            if m and y > 48 * k and x > 120 * k and int(m[1]) < 24 and int(m[2]) < 60:
                times.setdefault(int(m[1]) * 60 + int(m[2]), y)

        # Count the rows ourselves: a stop must never go missing without us knowing.
        for y in self._row_centres(g, k):
            if not any(abs(y - v) < 11 * k for v in times.values()):
                cell = g.crop((int(150 * k), int(y - 13 * k), g.width, int(y + 13 * k)))
                m = next((m for scale in (3, 2, 4) for l in ocr(
                    ImageOps.expand(cell, 20, 45), scale=scale)
                    if (m := re.search(r"(\d{2})\W{0,2}(\d{2})$", l[2]))), None)
                if m and int(m[1]) < 24 and int(m[2]) < 60:
                    times.setdefault(int(m[1]) * 60 + int(m[2]), y)
                else:
                    missed.append(y)

        def names(lines, y):
            for x, ly, s, _ in lines:
                if abs(ly - y) < 12 * k and x < 60 * k and not re.search(r"\d", s) \
                        and not same(s, "Terminate", 75):
                    s = " ".join(re.sub(r"[^A-Za-z'.&\- ]", "", s).split())
                    if len(norm(s)) > 2 and not (train and same(s, train, 80)):    # that's whose train it is
                        yield self._right(s)

        found, done = {}, {}
        for t, y in times.items():
            clean = next(names(plain, y), None)
            reads = {n for ls in struck for n in names(ls, y)}
            crossed = done[t] = self._crossed(g, k, y)
            every = lambda: reads | ({clean} if clean else set())
            name, sure = stations.find(every(), crossed)
            if not sure and (crossed or not clean) and len(self.rows.get(t, Stop("")).reads) < 3:
                row = g.crop((int(20 * k), int(y - 13 * k), int(157 * k), int(y + 13 * k)))
                for pick in (np.maximum, np.minimum):
                    one = self._unstrike(row, k, pick, 0)
                    reads |= {n for scale in (2, 4) for n in names(
                        [(0, y, l[2], None) for l in ocr(one, scale=scale, invert=True)], y)}
                name, sure = stations.find(every(), crossed)
            found[t] = Stop(name or clean or next(iter(sorted(reads)), ""), sure or bool(clean) and not crossed, every())

        if self._changed(found, fits):
            self.reset()
            self.train = train
        if fits and found:
            if not any(t in self.rows for t in found):
                self.rows = {}                      # nothing in common: another service
            self.unreadable = set()
        for t, new in found.items():
            old = self.rows.get(t)
            if not new.reads:
                if not old:
                    self.unreadable.add(t)
                continue
            self.unreadable.discard(t)
            if old is None:
                self.rows[t] = new
            elif not old.clean:
                old.reads |= new.reads
                if new.clean:
                    old.name, old.clean = new.name, True
                elif name := stations.find(old.reads, True)[0]:
                    old.name = name

        # Stops only count as neighbours if they were on screen together, one row apart. So
        # scrolling too fast, or a row we couldn't read, leaves a gap instead of a wrong "complete".
        rows = sorted((y, t) for t, y in times.items())
        self.links |= {(a[1], b[1]) for a, b in zip(rows, rows[1:]) if b[0] - a[0] < 46 * k}
        self.fits = fits
        self.seen = {"head": True, "rows": [(up + cut + y, t, self.rows[t].name if t in self.rows else "") for y, t in rows],
                     "missed": [up + cut + y for y in missed]}
        big = [t for t, y in times.items() if self._dot(g, k, y) > 10 * k]
        self.current = big[0] if len(big) == 1 and big[0] in self.rows else None
        # Stops are crossed out as the train leaves them, so the first one that isn't is where we are.
        # Two looks must agree, and the crossed ones must all come first.
        order = [done[t] for _, t in rows]
        n = sum(order)
        said = rows[n][1] if 0 < n < len(rows) and all(order[:n]) and (rows[n - 1][1], rows[n][1]) in self.links else None
        self.settled = said == self._said
        if said is not None:
            self.current = said if said == self._said and said in self.rows else None
        self._said = said
        if fits and found:
            self.top = self.bottom = not missed
            return True
        if any(same(l[2], "Terminate", 75) for l in plain) and rows and not any(y > rows[-1][0] for y in missed):
            self.bottom = True
        # the timeline runs up under the header whenever there is more above
        a = np.asarray(g)
        strip = a[int(48 * k):int(54 * k), int(8 * k):int(13 * k)]
        if rows and strip.max() < 130 and not any(y < rows[0][0] for y in missed):
            self.top = True
        return True

    def _changed(self, found, fits):
        """True when what's on screen can't be the service we remember."""
        for t, new in found.items():
            old = self.rows.get(t)
            if old and new.clean and old.clean and not same(new.name, old.name, 70):
                return True                         # same time, different place
            if new.clean:
                was = next((u for u, r in self.rows.items() if r.clean and same(r.name, new.name)), t)
                if was != t:
                    return True                     # same place, different time
            if not old and self.complete and not fits:
                return True                         # a stop missing from a full list
        return False

    def ordered(self):
        return [self.rows[t].name for t in self._times()]

    def _times(self):
        ts = sorted(self.rows)
        if ts and ts[-1] - ts[0] > 720:             # runs past midnight
            ts.sort(key=lambda t: (t + 720) % 1440)
        return ts

    def is_clean(self, name):
        """False for a stop only ever seen crossed out, whose reading can't be trusted."""
        return any(r.clean for r in self.rows.values() if r.name == name)

    def find(self, *names):
        """Best stop for any reading of a station name, and how alike they are (0-100)."""
        best, real = ("", 0), stations.name(names[0])
        for r in self.rows.values():
            score = max((fuzz.ratio(look(a), look(b)) for a in ([real] if real else names)
                         for b in (r.reads if real and r.reads else r.reads | {r.name}) if a and b), default=0)
            if real and stations.name(r.name):          # both are stations we know, so alike isn't good enough
                if stations.name(r.name) == real:
                    score = 100 if r.clean else max(score, 90)
                else:
                    score = min(score, 50 if r.clean else 84)
            if score > best[1]:
                best = (r.name, score)
        return best


# ---------- where to click ----------
# Each part's place on its card, in pixels at 1080p: left, top, right, bottom.
PHONE = {"From": (5, 50, 146, 107), "To": (152, 50, 293, 107), "Type": (5, 109, 172, 140),
         "Class": (5, 109, 172, 140), "Fourthcard": (5, 149, 146, 180), "Date": (152, 149, 293, 180)}
PAPER = {"Type": (9, 3, 172, 26), "Date": (176, 30, 276, 60), "From": (11, 44, 172, 62), "To": (11, 62, 172, 80),
         "Class": (30, 92, 206, 109), "Fourthcard": (30, 109, 206, 127)}
CARD = {"title": (22, 10, 258, 38), "until": (6, 147, 106, 181)}
POPUP = {n: (-150, 11 + 18 * i, 149, 29 + 18 * i)
         for i, n in enumerate(("From", "To", "Date", "Type", "Class", "Fourthcard"))}
KICK = (902, 1039, 1125, 1073)


def spots(why, t, boxes, size):
    """Boxes to draw around what's wrong, for a list of (part, message)."""
    W, H = size
    k = H / 1080
    if why and why[0][0] == "No ticket":
        return [tuple(int(v) for v in (W / 2 + (KICK[0] - 960) * k, KICK[1] * k, W / 2 + (KICK[2] - 960) * k, KICK[3] * k))]
    ticket = card = None
    for b in boxes:
        w, h = (b[2] - b[0]) / k, (b[3] - b[1]) / k
        if 286 < w < 312 and 355 < h < 395:
            ticket = (b[0], b[1], PHONE)
        elif 286 < w < 312 and 155 < h < 190:
            ticket = (b[0], b[1], PAPER)
        elif 264 < w < 286 and 330 < h < 362:
            card = (b[0], b[1], CARD)
    if ticket is None and t is not None and t.popup:
        ticket = (*t.popup, POPUP)
    out = []
    for part, message in why:
        on, name = ticket, part
        if part == "Fourthcard" and message.startswith(("expired", "shows")):
            on, name = card, "until" if message.startswith("expired") else "title"
        if on:
            x, y, places = on
            l, top, r, b = places[name]
            rect = tuple(int(v) for v in (x + l * k, y + top * k, x + r * k, y + b * k))
            if rect not in out:
                out.append(rect)
    return out


# ---------- verdict ----------
_CLASS = re.compile(r"(?i)\b(first|[1il]st|standard|class|only|tickets?)\b")


def _base(s):
    s = _CLASS.sub(" ", s)
    return norm(re.sub(r"(?i)\b(singles?|returns?|day)\b", " ", s))


def check(t, rules, sched):
    """Return (verdict, [(field, message)])."""
    bad, unsure = [], []

    # ticket type
    base = _base(t.kind)
    allowed = [b for b in map(_base, rules.allowed) if b]
    blocked = [b for b in map(_base, rules.blocked) if b]
    if allowed:
        allowed.append("advance")       # the game accepts these without listing them
    if not (rules.allowed or rules.blocked):
        unsure.append(("Type", "can't read the valid types"))
    elif not base:
        unsure.append(("Type", "can't read the ticket type"))
    elif any(fuzz.ratio(base, b) >= 88 for b in blocked) or (
            allowed and not any(fuzz.ratio(base, b) >= 88 for b in allowed)):
        bad.append(("Type", f"{t.kind} not valid"))

    # class
    a, b = " ".join(rules.allowed).lower(), " ".join(rules.blocked).lower()
    first_only = rules.first_area or ("first" in a and "standard" not in a) or "standard" in b
    if first_only:
        if t.first is None:
            unsure.append(("Class", "can't read the class"))
        elif not t.first:
            bad.append(("Class", "Standard ticket, First Class only"))

    # date
    if not t.day or not rules.today:
        unsure.append(("Date", "can't read the date"))
    elif t.day != rules.today:
        shown = t.day.strftime("%d %b %Y")
        if t.day < rules.today:
            bad.append(("Date", f"ran out on {shown}" if t.dated == "until" else f"{shown} is not today"))
        elif t.dated == "until" or not t.dated and t.is_return:
            if rules.returns_until and t.day > rules.returns_until:
                bad.append(("Date", f"until {shown} is longer than any ticket lasts"))
            elif not t.dated:
                unsure.append(("Date", f"is it valid ON or UNTIL {shown}?"))
        else:
            bad.append(("Date", f"only valid on {shown}"))

    if t.day and t.other_day and t.day != t.other_day and not t.is_return:
        unsure.append(("Date", "the two dates on the ticket differ"))

    # Fourthcard
    if t.card or t.discount:
        if not t.card:
            bad.append(("Fourthcard", f"needs {t.discount}, no card shown"))
        else:
            fits = card_matches(t.card, t.discount) if t.discount else True
            if fits is None:
                unsure.append(("Fourthcard", "title is covered, check it's " + t.discount))
            elif not fits:
                bad.append(("Fourthcard", f"shows {t.card}, ticket says {t.discount}"))
            if not t.card_until:
                unsure.append(("Fourthcard", "can't read the expiry, move it clear"))
            elif rules.today and t.card_until < rules.today:
                bad.append(("Fourthcard", f"expired {t.card_until:%d %b %Y}"))

    # stations
    hits = {}
    for label, name in (("From", t.origin), ("To", t.dest)):
        if not name:
            unsure.append((label, "can't read the station"))
            continue
        stop, score = sched.find(name, *t.more.get(label, []))
        if score >= 85:
            hits[label] = stop
        elif not sched.rows:
            unsure.append((label, "can't see the schedule"))
        elif score >= 74 or score >= 55 and not sched.is_clean(stop):
            unsure.append((label, f"{name}, probably {stop}"))
        elif stations.codes and not stations.name(name):
            unsure.append((label, f"{name} isn't a station I know"))
        elif sched.complete:
            bad.append((label, f"we don't call at {name}"))
        elif sched.fits:
            unsure.append((label, f"{name}, can't read every stop"))
        else:
            unsure.append((label, f"{name} not seen yet, scroll the schedule"))
    if hits.get("From") and hits.get("To"):
        order = sched.ordered()
        if not t.is_return and order.index(hits["From"]) >= order.index(hits["To"]):
            unsure.append(("To", "looks like the wrong direction"))

    if bad:
        return INVALID, bad
    if unsure:
        return CHECK, unsure
    # Guard Handbook: Advance is good at any time, but only for its own date and train
    return VALID, [("Advance", "check it's for this train")] if base == "advance" else []

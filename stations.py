"""Every station in the game, from stations.txt, so a misread name can be put right.

The newest list on GitHub is used, so a station can be added there without a new version of the program.
A name is only changed if it's close to exactly one station. It's never forced to be one.
"""
import re
import threading
import urllib.request
from pathlib import Path

from rapidfuzz import fuzz

from paths import ASSETS, DATA

URL = "https://raw.githubusercontent.com/DJKieranl29/br-ticket-checker/main/stations.txt"
SURE, CLEAR = 84, 8             # how alike a name has to be, and how far ahead of the next station
ROUGH, FAR = 62, 15             # the same for a crossed-out stop, which reads badly


def norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def look(s):
    """Fold letters the reader mixes up, so Flcctwood still equals Fleetwood."""
    s = norm(s)
    for a, b in (("cl", "d"), ("rn", "m"), ("e", "c"), ("i", "l"), ("j", "l")):
        s = s.replace(a, b)
    return s


def parse(text):
    """(date of the list, {code: station}) from stations.txt."""
    when = re.search(r"^# (\d{4}-\d\d-\d\d)", text, re.M)
    found = {m[1]: m[2].strip() for m in re.finditer(r"^([A-Z]{3}) +([A-Z][A-Za-z '&,.()-]+)$", text.replace("\r", ""), re.M)}
    return when[1] if when else "", found


class Stations:
    def __init__(self, files=(ASSETS / "stations.txt", DATA / "stations.txt")):
        self.when, self.codes, self.also = "", {}, ()
        for f in files:
            try:
                self.use(Path(f).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass

    def use(self, text):
        """Take this list if it's newer and looks whole."""
        when, codes = parse(text)
        if when > self.when and len(codes) >= 40:
            self.when, self.codes = when, codes
            self._index()
            return True
        return False

    def add(self, names):
        """Stations you've typed in yourself."""
        self.also = tuple(names)
        self._index()

    def _index(self):
        every = [*self.codes.values(), *self.also]
        self.looks, self.known = [(look(n), n) for n in every], {norm(n): n for n in every}

    def name(self, text):
        """The proper spelling if this is exactly a station, else ""."""
        return self.known.get(norm(text), "") if self.codes else ""

    def find(self, reads, rough=False):
        """(the station these readings are of or "", whether that's certain)"""
        if not self.codes:
            return "", False
        best = {}
        for r in {look(r) for r in reads if r} - {""}:
            for seen, n in self.looks:
                best[n] = max(best.get(n, 0), fuzz.ratio(r, seen))
        top = sorted(best.items(), key=lambda x: -x[1])[:2]
        if not top:
            return "", False
        (n, score), ahead = top[0], top[0][1] - (top[1][1] if len(top) > 1 else 0)
        if score >= SURE and ahead >= CLEAR:
            return n, True
        return (n, False) if rough and score >= ROUGH and ahead >= FAR else ("", False)

    def refresh(self, url=URL, keep=DATA / "stations.txt"):
        """Look for a newer list, without holding anything up."""
        def go():
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "br-ticket-checker"}), timeout=10) as r:
                    text = r.read(1 << 18).decode("utf-8")
                if self.use(text):
                    keep.write_text(text, encoding="utf-8")
            except (OSError, ValueError):
                pass
        t = threading.Thread(target=go, daemon=True)
        t.start()
        return t


stations = Stations()

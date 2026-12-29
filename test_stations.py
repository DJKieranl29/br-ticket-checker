"""Tests for the station list. Run: python test_stations.py"""
import http.server
import tempfile
import threading
from datetime import date
from pathlib import Path

import checker as c
from stations import Stations, look, parse

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


here = Path("stations.txt")
text = here.read_text(encoding="utf-8")
S = Stations([here])
names = list(S.codes.values())
lines = [l for l in text.splitlines() if l and l[0] != "#"]
ok("every line of the list is understood", len(names) == len(lines) >= 69, len(names), len(lines))
ok("no two stations look the same", len({look(n) for n in names}) == len(names))
ok("every station is found as itself", all(S.find([n]) == (n, True) for n in names), [n for n in names if S.find([n]) != (n, True)])
for read, want in (("Lcaton", "Leaton"), ("I-eaton", "Leaton"), ("Belmond Crccn", "Belmond Green"), ("Avonhill Silvcrton", "Avonhill Silverton"),
                   ("St celyn", "St Celyn"), ("Cwithen", "Gwithen"), ("West Norringtcn", "West Norrington"), ("Norringtcn", "Norrington"),
                   ("Freston Junction VA", "Freston Junction")):
    ok(f"{read} is {want}", S.find([read]) == (want, True), S.find([read]))
ok("a badly read crossed-out stop is worked out, but not as certain", S.find(["Fee-seen-Jenee-ion"], True) == ("Freston Junction", False))
ok("but only for a crossed-out stop", S.find(["Fee-seen-Jenee-ion"]) == ("", False))
for read in ("Dorian's train", "Anytime Day Return", "Any Permitted", "Avonhi", "Bumeptd--eeeeh", "Avonhill Silvertost Porthen, Victoria Road", "", "Terminate"):
    ok(f"{read!r} is never forced to be a station", S.find([read], True) == ("", False), S.find([read], True))
lost = []
for code, n in S.codes.items():                             # a new station that isn't on the list yet
    less = Stations([])
    less.use("# 2030-01-01\n" + "".join(f"{k} {v}\n" for k, v in S.codes.items() if k != code))
    if less.find([n], True)[1] or less.find([n])[0]:
        lost.append((n, less.find([n], True)))
ok("a station missing from the list is never taken for another for certain", not lost, lost)

T = lambda a, b, **k: c.Ticket(kind="Anytime Day Single", origin=a, dest=b, day=date(2026, 12, 28), first=False, **k)
R = c.Rules(today=date(2026, 12, 28), allowed=["Anytime"])


def sched(*stops):
    s = c.Schedule()
    s.rows = {60 + i: c.Stop(n, clean, {n}) for i, (n, clean) in enumerate(stops)}
    s.top = s.bottom = True
    s.links = {(60 + i, 61 + i) for i in range(len(stops) - 1)}
    return s


line = sched(("Leaton", True), ("Norrington", True), ("Cressford", True))
ok("West Norrington isn't Norrington", c.check(T("Leaton", "West Norrington"), R, line)[0] == c.INVALID, c.check(T("Leaton", "West Norrington"), R, line))
ok("Mereford isn't Cressford", c.check(T("Leaton", "Mereford"), R, line)[0] == c.INVALID)
ok("a name that isn't a station needs a look", c.check(T("Leaton", "Any Permitted"), R, line)[0] == c.CHECK)
rough = sched(("Leaton", True), ("Freston Junction", False), ("Norrington", True))
ok("a stop that was worked out counts", c.check(T("Leaton", "Freston Junction"), R, rough)[0] == c.VALID, c.check(T("Leaton", "Freston Junction"), R, rough))
rough.rows[61] = c.Stop("Freston Junction", False, {"Fee-seen-Jenee-ion"})
ok("and isn't mixed up with another", c.check(T("Leaton", "Forestdale"), R, rough)[0] == c.INVALID and c.check(T("Leaton", "Freston Junction"), R, rough)[0] == c.VALID,
   c.check(T("Leaton", "Forestdale"), R, rough))
t = T("Lcaton", "", more={"To": ["Norringtcn"]})
ok("names on tickets are put right", c.proper_names(t) and (t.origin, t.dest) == ("Leaton", "Norrington"), t)
t = T("Leaton", "Any Permitted")
ok("or left alone", not c.proper_names(t) and t.dest == "Any Permitted")

page = [text.replace("# 2026", "# 2036").replace("LTN Leaton", "LTN Leaton\nZZZ Newtown")]


class Hub(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(page[0].encode())

    def log_message(self, *a):
        pass


hub = http.server.HTTPServer(("127.0.0.1", 0), Hub)
threading.Thread(target=hub.serve_forever, daemon=True).start()
url, keep = f"http://127.0.0.1:{hub.server_port}/", Path(tempfile.mkdtemp()) / "stations.txt"
S.refresh(url, keep).join()
ok("a newer list is fetched and kept", S.name("newtown") == "Newtown" and Stations([here, keep]).name("Newtown") == "Newtown")
for what, page[0] in (("an older list", text), ("a broken page", "<html>"), ("a half list", "# 2040-01-01\nLTN Leaton\n")):
    S.refresh(url, keep).join()
    ok(f"{what} is ignored", len(S.codes) == len(names) + 1)
ok("Windows line endings are fine", parse(text.replace("\n", "\r\n"))[1] == parse(text)[1])
print("failed:", bad)
raise SystemExit(bool(bad))

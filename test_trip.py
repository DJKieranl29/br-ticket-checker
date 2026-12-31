"""Tests for the journey timers. Run: .venv\\Scripts\\python test_trip.py"""
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import checker as c
import trip as T
from store import Journeys, Settings

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


for text, want in (("T Unlock Doors", T.OPENING), ("R Open Local", T.OPENING), ("Doors open", T.OPEN),
                   ("Watch for hazards Wait until train has cleared the station", T.LEAVING), ("Doors 0pen", T.OPEN),
                   ("T Close Doors", T.CLOSING), ("T Close D@rs", T.CLOSING), ("Doors Closing Wait for doors to close", T.CLOSING),
                   ("Wait for Driver Driver is unlocking doors", T.OTHER), ("Local Door Closing Wait for local door to close", T.OTHER),
                   ("", None), ("4.", None), ("Buzz the driver", T.OTHER),
                   ("Doors open Waiting for driver to choose a route.", T.OPEN)):
    ok(f"message {text!r}", T.cue(text) == want, T.cue(text))

HAZARDS = "Watch for hazards. Wait until train has cleared the station."
for text, want in (("Watch for hazards Vait until train has cleare( the station", HAZARDS), ("T Close D@rs", "Close Doors"),
                   ("Wait for Driver Driver is unlockina doors", "Wait for Driver. Driver is unlocking doors."),
                   ("Watch for hazards Wait until train has", "Watch for hazards Wait until train has"),
                   ("Doors Closing", "Doors Closing"), ("Caution", "Caution"), ("", "")):
    ok(f"shown properly: {text!r}", T.proper(text) == want, T.proper(text))

FALSE = "Ticket Falsely Accepted Ticket invalid for the following reason: - "
for text, want in ((FALSE, True), ("Ticket Falsely Accepted Ticket invalid for the", True), ("Ticket Falsely Rejected", True),
                   ("Watch for hazards Wait until train has cleared the station", False), ("Unlock guard panel", False),
                   ("Doors open Waiting for driver to choose a route.", False), ("Local Door Closing Wait for local door to close", False),
                   ("Wait for Driver Driver is unlocking doors", False), ("Y Signal Bell Ru77 to alert driver", False), ("", False)):
    ok(f"note, not guarding: {text[:40]!r}", T.slip(text) == want)
ok("one reason", T.reasons(FALSE + "Destination not served by train") == ("Ticket Falsely Accepted", ["Destination not served by train"]))
ok("two reasons", T.reasons(FALSE.replace("reason", "reasons") + "Off-Peak not valid - Out of date")[1] == ["Off-Peak not valid", "Out of date"])
ok("no reasons yet", T.reasons("Ticket Falsely Accepted Ticket invalid for the")[1] == [])

tmp = Path(tempfile.mkdtemp())
S = c.Schedule()
S.train = "2K58 to Leaton"
for m, n in ((28, "Worham"), (36, "Fleetwood"), (38, "Rowton"), (43, "Belmond Green"), (45, "Bawtry Road"), (49, "Leaton")):
    S.rows[m] = c.Stop(n, True, {n})
ts = S._times()
S.links = set(zip(ts, ts[1:]))
S.top = S.bottom = True


class Sim:
    """Plays messages to a Trip at half-second steps."""

    def __init__(self, folder, start=36.5):
        self.t, self.start = 1000.0, start
        self.when = lambda: datetime(2026, 12, 29, 0, 0) + timedelta(minutes=self.minute())
        self.times, self.journeys = T.Times(folder / "t.json"), Journeys(folder / "j.json", self.when)
        self.trip = T.Trip(self.times, journeys=self.journeys)

    def minute(self):
        return self.start + (self.t - 1000) / 60

    def play(self, *steps):
        for kind, secs in steps:
            for _ in range(int(secs * 2)):
                self.t += .5
                self.trip.see(kind, S, self.t, self.minute() % 1440)

    def says(self):
        return self.trip.advice(S, self.t)


STOP = ((T.OPENING, 6), (T.OPEN, 10), (None, 14), (T.LEAVING, 5))       # 30 s of guarding
(tmp / "a").mkdir()
s = Sim(tmp / "a")
ok("says nothing before it knows where we are", s.says() is None)
s.play((None, 3), *STOP)
ok("knows we left Fleetwood", S.rows[s.trip.at].name == "Fleetwood" and s.trip.state == "running", s.trip.at)
ok("guarding timed", s.times.data["guarding"] == {"Fleetwood": [30]}, s.times.data)
ok("untimed run says about", "about" in s.says()[1].lower() and s.says()[0] == "Check tickets now", s.says())
s.play((None, 70), (T.OPENING, 6), (T.OPEN, 4))
ok("run timed", s.times.data["runs"] == {"Fleetwood > Rowton": [75]}, s.times.data)
ok("at Rowton, next run is good for checks", s.says()[0].startswith("Rowton: guarding 0:1") and "good for checks" in s.says()[1], s.says())
s.play((None, 20), (T.LEAVING, 5), (None, 60))
ok("long run: check now", s.says()[0] == "Check tickets now" and "Belmond Green" in s.says()[1], s.says())
run, _ = s.trip.expect(S, 38, 43)
s.play((None, run - (s.t - s.trip.since) - 20))
ok("nearly there: back to the doors", s.says()[0] == "Be at the doors" and s.says()[2], s.says())
s.play((None, 40))
ok("late: any moment", "any moment" in s.says()[1], s.says())
s.play(*STOP)
ok("two-minute gap: still time to check", s.says() [0] == "Check tickets now" and "Bawtry Road" in s.says()[1], s.says())
s.times.data["runs"]["Belmond Green > Bawtry Road"] = [55]
ok("short run ahead: stay at the doors", s.says()[0] == "Be at the doors", s.says())
j = s.journeys.all
ok("journey has its stops", len(j) == 1 and [x["name"] for x in j[0]["stops"]] == ["Fleetwood", "Rowton", "Belmond Green"], j)
ok("journey has its times", j[0]["stops"][1]["run"] == 75 and j[0]["stops"][0]["guarding"] == 30, j[0]["stops"])

s.journeys.ticket(S.train, "INVALID"); s.journeys.ticket(S.train, "VALID", True); s.journeys.ticket(S.train, "VALID")
ok("tickets counted, late Fourthcard corrected", (j[0]["valid"], j[0]["invalid"]) == (2, 0), j[0])
again = Journeys(tmp / "a" / "j.json", s.when)
ok("restart carries on the journey", len(again.current(S.train)["stops"]) == 3 and len(again.all) == 1)
ok("another train is a new journey", again.finish() is None and len(again.current("1A01 to Worham")["stops"]) == 0 and len(again.all) == 2)

(tmp / "b").mkdir()
s = Sim(tmp / "b")
s.play((None, 3), *STOP, (None, 40), (T.OPENING, 5), (None, 40))
ok("a door prompt alone isn't a station", s.trip.state == "running" and not s.times.data["runs"], s.trip.state)
s.t += 30                                       # game hidden, and it comes back at the doors
s.play((T.OPEN, 5), (None, 15), (T.LEAVING, 5))
ok("nothing saved when we weren't looking", not s.times.data["runs"] and s.times.data["guarding"] == {"Fleetwood": [30]}, s.times.data)

(tmp / "c").mkdir()
s = Sim(tmp / "c")
s.play((None, 3), *STOP, (None, 60 * 8.3), *STOP)
ok("a missed station isn't saved as one long run", not s.times.data["runs"], s.times.data)
ok("and finds its place again", S.rows[s.trip.at].name == "Bawtry Road", s.trip.at)

keep = S.rows, S.links
S.rows = {1438: c.Stop("Worham", True, {"Worham"}), 2: c.Stop("Hawley", True, {"Hawley"})}
S.links = {(1438, 2)}
(tmp / "d").mkdir()
s = Sim(tmp / "d", 1438.2)
s.play((None, 3), *STOP, (None, 180), *STOP)
ok("past midnight", list(s.times.data["runs"]) == ["Worham > Hawley"], s.times.data)
S.rows, S.links = keep

(tmp / "s.json").write_text('{"back": "x", "colour": "Beige", "arrow": false, "junk": 1}')
st = Settings(tmp / "s.json")
ok("bad settings fall back", st["back"] == 30 and st["colour"] == "Purple" and st["arrow"] is False and "junk" not in st.data)
st.set("back", 45)
ok("settings are remembered", Settings(tmp / "s.json")["back"] == 45)

(tmp / "e").mkdir()
s = Sim(tmp / "e", 10)                          # 26 minutes early at the first stop, as the game allows
S.current = 28
s.play((None, 3), (T.OPEN, 900))
ok("waiting early at the first stop: big dot says where", s.says() and "Leaves Worham at 00:28" in s.says()[1], s.says())
ok("and says it's waiting to depart, still guarding", s.says()[0] == "Waiting to depart" and s.says()[1].endswith("Still guarding."), s.says())
s.trip.free = True
ok("waiting for the driver: check tickets", s.says()[0] == "Check tickets now" and "Still guarding" not in s.says()[1], s.says())
s.trip.free = False
at, was = s.trip.at, s.trip.minute
for mins, kind, want in ((4, T.OPEN, True), (1, T.OPEN, True), (.4, T.OPEN, False), (4, T.OTHER, False), (4, T.LEAVING, False)):
    s.trip.minute = at - mins
    ok(f"first stop, {mins} min to go, {kind}: tickets {'fine' if want else 'blocked'}", s.trip.loading(kind, S) == want)
s.trip.at, s.trip.minute = S._times()[2], S._times()[2] - 4
ok("doors open further down the route: blocked", not s.trip.loading(T.OPEN, S))
s.trip.at, s.trip.minute = at, was
for text, want in (("Doors open Waiting for driver to choose a route.", True), ("Doors open Waitinq for dnver to", True),
                   ("Doors open", False), ("Watch for hazards Wait until train has cleared the station", False), ("Buzz the driver", False)):
    ok(f"waiting message {text!r}: {want}", T.waiting(text) == want)
S.current = 36
s.play((T.LEAVING, 5))
ok("a long wait for the off isn't saved", not s.times.data["guarding"] and s.journeys.all[0]["stops"][0]["guarding"] is None, s.times.data)
s.play((None, 60), (T.OTHER, 5), (T.OPEN, 10))
ok("run timed by the dot, though off timetable", list(s.times.data["runs"]) == ["Worham > Fleetwood"], s.times.data)
S.current = None

# "Doors open" is never seen at Rowton, as really happened
(tmp / "close").mkdir()
s = Sim(tmp / "close")
s.play((None, 3), *STOP, (None, 70), (T.OTHER, 20), (T.CLOSING, 6), (None, 8), (T.LEAVING, 5), (None, 40))
ok("Close Doors is proof of a stop too", s.trip.at == 38 and "Belmond Green" in s.says()[1], s.trip.at, s.says())
(tmp / "miss").mkdir()
s = Sim(tmp / "miss")
S.current = 36
s.play((None, 3), *STOP)
S.current = 38
s.play((None, 70), (T.OTHER, 20), (None, 10), (T.LEAVING, 5))
left = s.t - 4.5
ok("a stop missed altogether: still thinks it's coming up", s.trip.at == 36)
S.current = 43                                  # the game crosses Rowton out
s.play((None, 30))
ok("puts itself right once it's crossed out", s.trip.at == 38 and "Belmond Green" in s.says()[1], s.trip.at, s.says())
ok("and counts from when it really left", abs(s.trip.since - left) < 1, s.trip.since, left)
ok("the journey has the missed stop once", [x["name"] for x in s.journeys.all[0]["stops"]] == ["Fleetwood", "Rowton"], s.journeys.all[0]["stops"])
ok("no made-up run is saved", not s.times.data["runs"], s.times.data)
s.play((None, 60 * 2.5), (T.OPEN, 10), (None, 20), (T.LEAVING, 2))
ok("the next stop is right, though the crossing lags behind", s.trip.at == 43, s.trip.at)
S.current = 38                                  # the timetable was covered, so that's old news
s.play((None, 5))
ok("never goes backwards", s.trip.at == 43, s.trip.at)
S.current = None
(tmp / "end").mkdir()
s = Sim(tmp / "end", 45.0)
s.play((None, 3), *STOP, (None, 25))
ok("no summary at a stop along the way, however long", s.trip.at == 45 and s.journeys.done is None, s.trip.at)
s.play((None, 200), (T.OPEN, 19))
ok("nor just after arriving at the last one", s.trip.at == 49 and s.journeys.done is None, s.trip.at, s.says())
s.play((T.OPEN, 2))
ok("the summary's there after 20 seconds, even with the doors still open", s.journeys.done and s.journeys.done["stops"][-1]["name"] == "Leaton")
s.journeys.done = None
s.play((T.CLOSING, 5), (None, 60))
ok("and only once", s.journeys.done is None)
(tmp / "turn").mkdir()
s = Sim(tmp / "turn", 45.0)
s.trip.state, s.trip.at, s.trip.since = "station", 49, s.t
B = c.Schedule()
B.train = S.train
for m, n in ((60, "Leaton"), (64, "Bawtry Road"), (72, "Worham")):
    B.rows[m] = c.Stop(n, True, {n})
B.links, B.top, B.bottom, B.current = {(60, 64), (64, 72)}, True, True, 60
s.trip.see(T.OPEN, B, s.t + 1, 55)
ok("turned round under the same name: at the new first stop", s.trip.at == 60 and s.trip.loading(T.OPEN, B), s.trip.at)
print("failed:", bad)

"""Tests for driver mode, on a drawn copy of the driver's box. Run: .venv\\Scripts\\python test_driver.py"""
from PIL import Image, ImageDraw

import checker as c
import debug
import driver
import lens
import overlay
import system
from ui import font

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


def cab(W, H, z=1.0, far="0.35 miles", at=None, way="Stop", name="Victoria Docks"):
    """A dark cab with the box in its usual corner, or its top left corner at `at`. z: how big the game draws it."""
    im = Image.new("RGB", (W, H), (28, 31, 36))
    d = ImageDraw.Draw(im)
    x, y = at or (W - 7 - 268 * z, H - 7 - 122 * z)
    d.rounded_rectangle((x, y, x + 268 * z, y + 122 * z), 10 * z, fill=(52, 52, 64))
    put = lambda px, py, text, size, side="l", face="text": d.text((x + px * z, y + py * z), text, font=font(face, size * z), fill="white", anchor=side + "m")
    put(8, 16, way, 14)
    put(8, 32, name, 18, face="semi")
    put(260, 32, "03:03", 16, "r", "semi")
    put(8, 49, "Platform 3", 14)
    put(8, 68, "Then pass", 13)
    put(8, 84, "Leaton - P2", 14)
    put(260, 84, "03:04", 14, "r")
    put(8, 107, f"in {far}", 14)
    put(260, 107, "02:59:14", 16, "r", "semi")
    return im


for text, want in (("in 0.91 miles", .91), ("in 0,38 miles", .38), ("in O.4O miles", .4), ("in 12.5 miles", 12.5), ("in 440 yards", .25),
                   ("Platform 3", None), ("Leaton", None), ("", None)):
    got = driver.miles(text)
    ok(f"distance {text!r}", got == want or got and want and abs(got - want) < .001, got)

for W, H, z in ((1920, 1080, 1), (1280, 720, 1), (2560, 1440, 1.5), (3840, 2160, 2), (3440, 1440, 1.5), (1700, 960, 1)):
    n = 1.0 if system.MAC else system.zoom(H)
    im = cab(W, H, z)
    im = im.resize((round(W * n), round(H * n)), Image.LANCZOS) if n != 1 else im
    c.px, box = n, (0, 0, *im.size)
    ui = z * n * 1080 / im.height
    c.ui = 1.0 if abs(ui - 1) < .045 else ui
    got = driver.look(im.crop, box)
    ok(f"{W} x {H}", got and (got["name"], got["platform"], got["due"], got["miles"]) == ("Victoria Docks", "3", "03:03", .35), got)
c.ui = c.px = 1.0

W, H = 1920, 1080
box, plain = (0, 0, W, H), cab(W, H)
under = plain.copy()
ImageDraw.Draw(under).rectangle((1382, 960, 1766, 1072), fill=(22, 24, 31))
ok("our own panel over it: only a hint", driver.look(under.crop, box) == {}, driver.look(under.crop, box))
ok("not driving: nothing", driver.look(Image.new("RGB", (W, H), (60, 70, 60)).crop, box) is None)

# ---------- slanted writing, as it is for a station you're passing: a 1 there looks like a 7 ----------
for due in ("03:14", "03:11", "10:17", "21:41", "03:03", "17:59"):
    im = Image.new("RGB", (268 * 4, 122 * 4), (52, 52, 64))
    d = ImageDraw.Draw(im)
    d.text((32, 128), "Victoria Docks", font=font("text", 72), fill="white", anchor="lm")
    d.text((1010, 128), due, font=font("text", 66), fill="white", anchor="rm")
    im = im.transform(im.size, Image.AFFINE, (1, .2, -.2 * 128, 0, 1, 0), Image.BICUBIC, fillcolor=(52, 52, 64)).resize((268, 122), Image.LANCZOS)
    got = driver.straight(im, 32, 1.0)
    ok(f"slanted {due}", got == due, got)
ok("there's no 03:74", driver.real("03:74") == driver.real("25:10") == "" and driver.real("23:59") == "23:59")

# ---------- whichever lines can't be read, the miles never go to the station after ----------
from itertools import combinations
word = lambda text, x, y, w=60: (0, 0, text, (x, y - 7, x + w, y + 7))
whole = [word("Pass", 8, 16), word("Victoria Docks", 8, 32), word("03:03", 215, 32, 45), word("Platform 3", 8, 49), word("Then pass", 8, 68),
         word("Leaton - P2", 8, 84), word("03:04", 220, 84, 40), word("in 0.91 miles", 8, 107), word("02:59:14", 190, 107, 70)]
wrong = [gone for n in range(4) for gone in combinations(range(9), n)
         if (driver.understand([l for i, l in enumerate(whole) if i not in gone]) or {}).get("name") not in (None, "Victoria Docks")]
ok("any of up to 3 lines missing: never the wrong station", not wrong, len(wrong), [[whole[i][2] for i in g] for g in wrong[:6]])
got = driver.understand([l for l in whole if l[2] != "03:03"])
ok("its time missing: still the top one", got["name"] == "Victoria Docks" and got["miles"] == .91 and got["then"][0] == "Leaton", got)

# ---------- stood at a platform: no miles, half minutes, and when you're now expected to leave ----------
for text, want in (("03:32 h", "03:32\u00bd"), ("03:32 1/2", "03:32\u00bd"), ("03:321/2", "03:32\u00bd"), ("03:32 \u00bd", "03:32\u00bd"), ("03:32", "03:32"),
                   ("02:59:14", "02:59:14"), ("Expt. 03:35", ""), ("Leaton", "")):
    ok(f"time {text!r}", driver.clock(text) == want, driver.clock(text))
ok("half a minute is 30 seconds", driver.seconds("03:32\u00bd") - driver.seconds("03:32") == 30)
stood = [word("Depart", 8, 16), word("Victoria Docks", 8, 30), word("03:31", 221, 30, 38), word("Platform 4", 8, 47), word("Expt. 03:35 1/2", 174, 48, 82),
         word("Then pass", 8, 67), word("Leaton - P2", 8, 83), word("03:32 h", 211, 83, 48), word("At Platform", 8, 106, 73), word("03:35:45", 190, 107, 70)]
got = driver.understand(stood)
ok("at the platform", got["here"] and got["way"] == "Depart" and got["name"] == "Victoria Docks" and got["due"] == "03:31" and got["platform"] == "4", got)
ok("with the right one after", got["then"] == ("Leaton", "2", "03:32\u00bd"), got["then"])
wrong = [gone for n in range(4) for gone in combinations(range(10), n)
         if (driver.understand([l for i, l in enumerate(stood) if i not in gone]) or {}).get("name") not in (None, "Victoria Docks")]
ok("never the wrong station there either", not wrong, len(wrong), [[stood[i][2] for i in g] for g in wrong[:6]])

# ---------- moved somewhere else, and drawn round ----------
moved = cab(W, H, 1.2, at=(300, 500))


class Kept(dict):
    def set(self, key, value):
        self[key] = value


ok("moved: can't see it", not driver.look(moved.crop, box))
kept = Kept()
said = debug.settle("driver", (296, 494, 628, 652), moved.crop, box, kept)
ok("until a box is drawn round it", said == debug.KEPT and "driver" in lens.areas, said)
got = driver.look(moved.crop, box)
ok("then it reads it there", got and got["name"] == "Victoria Docks" and got["miles"] == .35, got)
x, y = overlay.spot("Driver", box, 384, 90)
ok("and the panel stays clear of it", y + 90 <= 500 or y >= 646, x, y)
lens.areas = {}
ok("an empty box isn't kept", debug.settle("driver", (900, 200, 1168, 322), moved.crop, box, kept) == debug.LOST and not lens.areas)
x, y = overlay.spot("Driver", box, 384, 90)
ok("usually just above it", y + 90 < 950 and x + 384 <= 1912, x, y)

got = driver.look(plain.crop, box)
ok("the one after", got["then"] and got["then"] == ("Leaton", "2", "03:04"), got)
ok("the game's clock", got["now"] == "02:59:14", got) if got["now"] else print("--   the clock can't be read here")

# ---------- when it comes up ----------
from datetime import datetime
from store import Settings
import tempfile
from pathlib import Path
s = Settings(Path(tempfile.mkdtemp()) / "settings.json")
t = [100.0]
D = driver.Driver(None, None, None, s, print, lambda: t[0], lambda: datetime(2026, 12, 30, 3, 0, 0))
see = lambda far, name="Leaton", way="Stop", now="": D.take({"way": way, "name": name, "platform": "2", "due": "03:03", "miles": far, "here": False,
                                                            "now": now, "then": ("Worham", "1", "03:09")}, box)
see(.2)
ok("as a guard: never", D.says() is None)
s.set("mode", "Driver")
see(.91)
ok("0.91 miles: hidden", D.says() == "hide")
see(.41)
ok("0.41 miles: hidden", D.says() == "hide")
see(.40)
got = D.says()
ok("0.40 miles: comes up", got != "hide" and got["name"] == "Leaton" and got["miles"] == .40, got)
ok("3 minutes to go", got["left"] == 180, got["left"])
see(None)
ok("one it can't read doesn't close it", D.says() != "hide" and D.says()["miles"] == .40)
see(.41)
ok("nor does wobbling at the edge", D.says() != "hide")
see(.1, now="03:04:00")
ok("late by the game's own clock", D.says()["left"] == -60, D.says()["left"])
see(2.1, "Worham", "Pass")
ok("past it: hidden again", D.says() == "hide")
see(.2, "Worham", "Pass")
ok("says when you're only passing", D.says()["passing"])
s.set("driver_pass", False)
ok("unless you don't want those", D.says() == "hide")
s.set("driver_pass", True)
s.set("driver_near", 1.0)
see(.9, "Leaton")
ok("as far out as you like", D.says() != "hide")
for key in ("driver_platform", "driver_time", "driver_then"):
    s.set(key, False)
got = D.says()
ok("shows only what you want", not got["platform"] and not got["due"] and got["left"] is None and got["then"] is None, got)
ok("settings are kept", Settings(s.path)["driver_near"] == 1.0 and Settings(s.path)["mode"] == "Driver")
s.path.write_text('{"mode": "Pilot", "driver_near": 7.5}')
ok("silly ones aren't", Settings(s.path)["driver_near"] == .4 and Settings(s.path)["mode"] == "Guard")
s.set("driver_time", True)
s.set("driver_then", True)
put = lambda way, far, here, then: D.take({"way": way, "name": "Leaton", "platform": "2", "due": "03:03", "miles": far, "here": here, "now": "", "then": then}, box)
put("Arrive", .03, False, ("Leaton", "2", "03:05"))
ok("nearly there", D.says()["miles"] == .03 and not D.says()["here"])
put("Depart", 0.0, True, None)
got = D.says()
ok("there: the old miles and times are gone", got["here"] and got["leaving"] and got["miles"] == 0 and got["then"] is None, got)
put("Depart", 0.0, True, ("Worham", "1", "03:09"))
ok("and what's after", D.says()["then"][0] == "Worham")
t[0] += 9
D.looking = True
ok("a slow computer: still up while it's reading", D.says() != "hide" and D.says() is not None)
D.looking = False
D.take(None, box)
ok("and one slow miss doesn't lose it", D.says()["name"] == "Leaton")
t[0] += 5
D.take(None, box)
ok("out of the cab: hidden", D.says() == "hide")
t[0] += 5
ok("game gone: as usual", D.says() is None)

for name in ("Leaton", "St Something Extremely Long Parkway International"):
    n = {"name": name, "passing": False, "here": False, "leaving": False, "platform": "2", "miles": .4, "due": "03:03", "left": -65, "then": ("Worham", "1", "03:09"), "part": 0.0}
    for k in (.6, 1, 2.5):
        pic, hot = driver.card(n, k)
        ok(f"card at {k}", abs(pic.width - 340 * k) < 2 and set(hot) == {"mode", "settings"}, pic.size, hot)
pic, _ = driver.card({**n, "platform": "", "miles": None, "due": "", "left": None, "then": None, "part": None})
ok("card with nothing on it", pic.height == 128)

# ---------- a sound of your own ----------
import shutil
import tkinter as tk
root = tk.Tk()
root.withdraw()
at = Path(tempfile.mkdtemp())
s = Settings(at / "settings.json")
played = []
real_tune, system.tune = system.tune, lambda path=None, aloud=True: played.append(path) if path else None
chime = driver.Chime(root, s, at)
chime.play()
ok("ours to start with", played and played[0].name == "near.wav", played)
system.tune = real_tune
mine = at / "My sound (1).wav"
shutil.copyfile(driver.sound("scan.wav"), mine)
can = system.tune(mine, aloud=False)
system.tune()
if can:
    ok("your own is kept", chime.use(mine) == "" and s["driver_tune"] == mine.name and chime.mine().read_bytes() == mine.read_bytes())
    mine.unlink()
    ok("even if you delete the first one", Settings(s.path)["driver_tune"] and chime.mine().exists())
    system.tune = lambda path=None, aloud=True: played.append(path) or True if path else None
    played.clear()
    chime.play()
    ok("and it's what plays", played == [chime.mine()], played)
    system.tune = real_tune
else:
    print("--   this computer has nothing to play sounds with")
(at / "not.mp3").write_bytes(b"not a sound" * 50)
was = s["driver_tune"]
ok("one that isn't a sound is refused", chime.use(at / "not.mp3") and s["driver_tune"] == was and not (at / "driver_trial.mp3").exists())
ok("so is the wrong kind", "wav" in chime.use(at / "song.txt") and "open" in chime.use(at / "gone.wav"))
chime.ours()
ok("back to ours", chime.mine() is None and not s["driver_tune"])
root.destroy()
print("failed:", bad)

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

# ---------- when it comes up ----------
t = [100.0]
D = driver.Driver(None, None, None, None, None, print, lambda: t[0])
see = lambda far, name="Leaton", way="Stop": D.take({"way": way, "name": name, "platform": "2", "due": "03:03", "miles": far}, box)
ok("on foot: as usual", D.says() is None)
D.take({}, box)
ok("a hint: steps aside to look", D.says() == "hide")
t[0] += 3
ok("then back", D.says() is None)
see(.91)
ok("0.91 miles: hidden", D.says() == "hide")
see(.41)
ok("0.41 miles: hidden", D.says() == "hide")
see(.40)
ok("0.40 miles: comes up", D.says()[1] == "Leaton" and "0.40 miles" in str(D.says()[2]), D.says())
see(None)
ok("one it can't read doesn't close it", D.says() != "hide")
see(2.1, "Worham", "Pass")
ok("past it: hidden again", D.says() == "hide")
see(.2, "Worham", "Pass")
ok("says when you're only passing", D.says()[2][0][1].startswith("Passing"), D.says())
t[0] += 5
D.take(None, box)
ok("out of the cab: as usual", D.says() is None)
print("failed:", bad)

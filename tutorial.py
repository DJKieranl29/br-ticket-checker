"""The first-time tutorial: a pretend game to try each thing in, one tutorial for guards and one for drivers.

Nothing in it touches the real game. It's left out of screen grabs, so its tickets are never read as real ones.
"""
import time
import tkinter as tk
from datetime import datetime

from PIL import Image, ImageDraw

import driver
import panel
import system
from ui import font, glyph

W, H = 580, 520
SCENE = 16, 52, 564, 330                            # where the pretend game goes
BG, EDGE, INK, SOFT, FAINT, HOT, QUIET = "#16181f", "#3a3e4c", "#f4f6fa", "#b0b6c4", "#6d7488", "#7c5cff", "#2a2e3b"
GOOD, SKY, PAPER, WRITING, STRIPE = "#7fe0a3", "#28374a", "#f6efda", "#231a12", "#f26a12"
STOPS = ("Benton", "Leaton", "Worham", "Rowton", "Belmond Green", "Freston Junction", "Tuffnell Town", "Hawley")
ROWS = 4                                            # how many stops show at once
FULL = .91                                          # miles away you start

#          what it's called, what to do, what it says once you have, what counts as doing it
GUARD = (("panel", "This is your panel", "It sits in the corner of the game and tells you what to do next. Click the cog on it.",
          "That's where your tickets, journeys, timings and settings are."),
         ("scroll", "Show it your timetable", "It learns your stops by reading the timetable. Scroll this one to the bottom, or use the arrows.",
          "All the stops are read. Do this on every new train, slowly."),
         ("valid", "Check a ticket", "Open a ticket in the game and you get a result straight away. This one's fine, so press E to accept it.",
          "Accepted. E and Q do the same as clicking the game's buttons."),
         ("invalid", "Spot a bad one", "What's wrong gets a box round it, and the panel says why. This train doesn't go to Hawley, so press E to reject it.",
          "Rejected. E won't accept a ticket that the checker says is invalid."),
         ("doors", "Doors come first", "Open a ticket when you should be at the doors and an alarm goes off. Press Q to cancel the ticket.",
          "Now you're free to watch the doors."),
         ("end", "You're ready", "Get on a train, scroll its timetable and start checking. If a result's wrong, press Wrong? on the panel to report it. "
          "Do this again any time from Tutorials, behind the cog.", ""))
DRIVER = (("drive", "Your screen stays clear", "Nothing's in the way until you're nearly at a station. Hold Drive to set off.",
           "There's your card. It goes away again once you've left the station."),
          ("cards", "Know the colours", "The colour tells you what's coming up. Press each one to see it.",
           "Orange: you stop there. Blue: you don't. Green: you're at the platform."),
          ("near", "Choose how early it comes up", "Pick how many miles away you'd like the card. This changes the real setting.",
           "Saved. Its sound, size and position are in Settings too."),
          ("switch", "Going back to guard", "This small button stays on screen while you drive. Press it to change what you're doing.",
           "It asks if you're a guard or a driver, like when it started."),
          ("end", "You're ready", "Take a train out and the card comes up by itself. Do this again any time from Tutorials, behind the cog.", ""))
#           the same, but done on one pretend train from start to finish
DOORS = (("walk", "Go to your local door", "The train's stopping. You can only unlock a guard panel when you're standing at it, so press your door to walk there.", "You're at the panel."),
         ("unlock", "Unlock the guard panel", "You're at your local door and the train's stopped, so unlock it.", "Unlocked."),
         ("local", "Open your local door", "Just yours for now. Everyone else's stay shut until you've looked outside.", "Your door's open."),
         ("out", "Step out of the train", "You can't see the whole platform from inside. Press yourself to step out.", "You're on the platform."),
         ("look", "Check the platform", "Look both ways. It should be secure and clear, with the whole train at the platform.", "Secure and clear."),
         ("open", "Open the doors", "It's safe, so let everyone on and off.", "Doors open."),
         ("close", "Close the doors when you're ready", "Wait until it's time to go and nobody's still getting on.", "Doors closing."),
         ("lights", "Check the orange lights are out", "Those are the interlock lights. One still on means a door isn't shut. Once they're all off, press All out.", "All out, so every door's shut."),
         ("in", "Step back in", "One last look along the train, then press yourself to get back on.", "You're back on."),
         ("shut", "Close your local door", "Only once you're inside.", "Your door's shut."),
         ("buzz", "Buzz the driver", "That tells the driver it's safe to go.", "The driver's buzzed back. You're off."),
         ("stay", "Stay at your local door", "Watch until the whole train has left the platform. Don't go and check tickets yet.", "The train's clear of the platform."),
         ("end", "That's how to guard", "Do it in that order at every stop. While you're guarding, the panel stops you checking tickets.", ""))
#        for when something in the game has been moved
MOVED = (("map", "Where it looks", "It only reads these places. Say you moved your points: their old box is now looking at nothing. Press the red box.", "That's the one to fix."),
         ("debug", "Open Debug", "Click the cog on your panel, then Debug.", "This is where you put it right."),
         ("over", "Show it over the game", "This puts the boxes on top of the real game.", "Now you can see where it's looking."),
         ("pick", "Pick what's moved", "There's a button for each place it reads. Yours is Points.", "It can't read your points there."),
         ("draw", "Press Draw it", "The thing you're fixing has to be on screen. For a ticket, open one first.", "The screen goes dark, ready to draw on."),
         ("box", "Drag a box round it", "Hold the left button and drag from one corner of your points to the other, right to the edges.", "It reads them, so it'll remember that place."),
         ("finish", "Press Done", "If you ever move it back, Put back goes to where it normally looks.", "All fixed."),
         ("end", "That's all there is to it", "It's the same for everything else. It only keeps a box it can read, so you can't break anything. "
          "Press Fix mine to do it on your own game now.", ""))
PLACES = (("Timetable", 8, 150, 100, 270), ("Ticket", 214, 70, 334, 190), ("Valid types", 470, 150, 540, 270), ("Buttons", 194, 244, 354, 270),
          ("Message", 184, 8, 364, 34), ("Points", 446, 8, 540, 34), ("Driver", 366, 210, 460, 270))      # inside the pretend game
NOW = 60, 64, 154, 90                               # where the points are now
PANEL = (("unlock", "Unlock"), ("local", "Local door"), ("open", "Open doors"), ("close", "Close doors"), ("buzz", "Buzz driver"))
SLOW = (1.6, 2.4, 4.2)                              # when each light goes out after closing: the last door sticks
WALK, BOARD, AWAY = 1.2, 4.0, 6.0                   # seconds to walk to the panel, for everyone to get on, and to leave the platform
MOVED_ = "If you've moved your HUD"
CARDS = (("stop", "Stopping", "#f2831f"), ("pass", "Passing", "#4da3ff"), ("here", "Platform", "#3ecb7c"))


class Lesson:
    """Where you've got to. No drawing or windows in here."""

    def __init__(self, mode, settings):
        self.mode, self.settings = mode, settings
        self.steps = DRIVER if mode == "Driver" else GUARD
        self.at, self.done = 0, set()
        self.top, self.read = 0, set(range(ROWS))   # the timetable
        self.miles, self.card, self.seen = FULL, "stop", set()

    @property
    def name(self):
        return self.steps[self.at][0]

    @property
    def ticked(self):
        return self.name in self.done

    def did(self, what):
        if what == self.name:
            self.done.add(what)

    def scroll(self, by):
        if self.name == "scroll":
            self.top = min(len(STOPS) - ROWS, max(0, self.top + by))
            self.read |= set(range(self.top, self.top + ROWS))
            if len(self.read) == len(STOPS):
                self.did("scroll")

    def key(self, key):
        """key: "E" or "Q"."""
        if key == {"valid": "E", "invalid": "E", "doors": "Q"}.get(self.name):
            self.did(self.name)

    def drive(self, seconds):
        """The Drive button's been held for this much longer."""
        if self.name == "drive":
            self.miles = max(0.0, self.miles - seconds * .14)
            if self.miles <= self.settings["driver_near"]:
                self.did("drive")

    def wait(self, seconds):
        """Time passing."""

    def moving(self):
        """Changes whenever the picture has moved on by itself."""

    def press(self, name):
        """Something was clicked. True if that ends the tutorial."""
        if name == "close" or name == "next" and self.name == "end":
            return True
        if name == "next":
            self.at += 1
        elif name == "back":
            self.at = max(0, self.at - 1)
        elif name in ("up", "down"):
            self.scroll(1 if name == "down" else -1)
        elif name in ("E", "Q"):
            self.key(name)
        elif name == "cog":
            self.did("panel")
        elif name == "chip":
            self.did("switch")
        elif name.startswith("card "):
            self.card = name[5:]
            self.seen.add(self.card)
            if len(self.seen) == len(CARDS):
                self.did("cards")
        elif name.startswith("near "):
            self.settings.set("driver_near", float(name[5:]))
            self.did("near")
        return False


class Steps(Lesson):
    """One job from start to finish. Doing the right thing moves it on, anything else says why not."""

    def __init__(self, mode, steps, settings):
        super().__init__("Guard", settings)
        self.steps, self.mode, self.age = steps, mode, 0.0      # age: seconds since the last step
        self.said, self.nudge, self.going = "", "", False

    def past(self, name):
        """True once that step's been done."""
        return self.at > [s[0] for s in self.steps].index(name)

    def _on(self):
        self.done.add(self.name)
        self.said, self.nudge, self.age, self.going = self.steps[self.at][3], "", 0.0, False
        self.at += 1


class Moved(Steps):
    """Putting its boxes right after moving something in the game."""

    def __init__(self, settings):
        super().__init__(MOVED_, MOVED, settings)
        self.start = self.rect = None                   # the box being drawn, inside the pretend game

    def press(self, name):
        if name == "close it" or name == "next" and self.name == "end":
            return True
        if name == "again":
            self.__init__(self.settings)
        elif name == "next":
            if self.name == "box":
                self.rect = NOW
            self._on()
        elif name == self.name:
            self._on()
        elif self.name not in ("end", "box"):
            self.nudge = "That one's fine. Points is the one that's moved." if name.startswith("part") else "That's not next. Have a look at the step below."
        return False

    def drag(self, x, y, how):
        """how: "down", "move" or "up"."""
        if self.name != "box":
            return
        if how == "down":
            self.start, self.rect, self.nudge = (x, y), None, ""
        elif self.start:
            (a, b), self.rect = self.start, None
            l, t, r, e = self.rect = min(a, x), min(b, y), max(a, x), max(b, y)
            if how == "up":
                self.start = None
                gaps = NOW[0] - l, NOW[1] - t, r - NOW[2], e - NOW[3]
                if r - l < 20 or e - t < 10:
                    self.nudge = "Too small. Keep the button held while you drag."
                elif min(gaps) < -4:
                    self.nudge = "Some of it's outside your box. Try again."
                elif max(gaps) > 16:
                    self.nudge = "Too loose. Go right to its edges."
                else:
                    self._on()


class Doors(Steps):
    """The whole job at one station."""

    def __init__(self, settings):
        super().__init__("How to guard", DOORS, settings)
        self.looked = set()                             # going: walking to the panel

    def lit(self):
        """Which orange lights are on."""
        if self.name == "lights":
            return [self.age < t for t in SLOW]
        return [self.past("open") and not self.past("lights")] * len(SLOW)

    def wait(self, seconds):
        self.age += seconds
        if self.name == "stay" and self.age >= AWAY or self.going and self.age >= WALK:
            self._on()

    def moving(self):
        return round(min(self.age, AWAY) / .05) if self.going or self.name in ("close", "lights", "stay") else 0

    def press(self, name):
        if name == "close it" or name == "next" and self.name == "end":
            return True
        now = self.name
        if name == "local" and now == "shut":
            name = "shut"
        if name == "again":
            self.__init__(self.settings)
        elif name == "next":
            self._on()
        elif now == "walk":
            if name == "you":
                if not self.going:
                    self.going, self.age, self.nudge = True, 0.0, ""
            elif not self.going:
                self.nudge = "Not yet. You're not at the panel. Go to your local door first."
        elif name in ("left", "right"):
            if now == "look":
                self.looked.add(name)
                self.nudge = ""
                if len(self.looked) == 2:
                    self._on()
        elif name == "you" and now in ("out", "in"):
            self._on()
        elif name == "you" and now == "stay":
            self.nudge = "Not yet. Part of the train's still at the platform."
        elif now == "close" and name == "close" and self.age < BOARD:
            self.nudge = "Not yet. Someone's still getting on."
        elif now == "lights" and name == "lights" and any(self.lit()):
            self.nudge = "Not yet. One's still on, so that door isn't shut."
        elif name == now:
            self._on()
        elif now != "end":
            self.nudge = {"open": "Not yet. Check it's safe outside first.", "buzz": "Not yet. The train isn't ready to go.",
                          "unlock": "That's already unlocked."}.get(name, "That's not next. Have a look at the step below.")
        return False


def card(which, miles, near):
    """What the driver card shows here."""
    here = which == "here"
    return {"here": here, "leaving": False, "name": "Belmond Green" if which == "pass" else "Leaton", "passing": which == "pass", "platform": "2",
            "miles": 0.0 if here else miles, "due": "14:32", "left": None if here else 20 + miles * 150,
            "then": ("Worham", "1", "14:38"), "part": 1 if here else max(0.0, min(1.0, 1 - miles / near))}


def draw(l, z, hover=None, blink=False):
    """(picture, {what can be clicked: where}). z: pixels for each unit."""
    s, hot = 2 * z, {}
    img = Image.new("RGB", (round(W * s), round(H * s)), BG)
    d = ImageDraw.Draw(img)
    p = lambda *v: tuple(n * s for n in v)
    name, title, todo, after = l.steps[l.at]
    ticked, x0, y0, x1, y1 = l.ticked, *SCENE

    def text(x, y, say, face, size, ink, anchor="lm"):
        d.text(p(x, y), say, font=font(face, size * s), fill=ink, anchor=anchor)

    def spot(what, *box):
        hot[what] = tuple(n * z for n in box)

    def button(what, say, l_, t, r, b, back, ink=INK, key=None, size=13):
        if what == hover:
            back = "#%02x%02x%02x" % tuple(min(255, int(back[i:i + 2], 16) + 18) for i in (1, 3, 5))
        d.rounded_rectangle(p(l_, t, r, b), 7 * s, fill=back)
        mid = (l_ + r) / 2 + (13 if key else 0)
        text(mid, (t + b) / 2, say, "semi", size, ink, "mm")
        if key:                                     # the key to press, drawn as one
            at = mid - font("semi", size * s).getlength(say) / s / 2 - 17
            d.rounded_rectangle(p(at - 9, (t + b) / 2 - 9, at + 9, (t + b) / 2 + 9), 4 * s, fill=INK)
            text(at, (t + b) / 2, key, "bold", 12, BG, "mm")
        spot(what, l_, t, r, b)

    def ring(l_, t, r, b):
        """Shows what to press until it's been pressed."""
        if not ticked:
            n = 5 if blink else 3
            d.rounded_rectangle(p(l_ - n, t - n, r + n, b + n), 9 * s, outline="#ffd24a", width=round(2.5 * s))

    def paste(made, right, bottom, k):
        """Put a real panel or card with its bottom right corner here. Returns its top left, in units."""
        pic, spots = made
        wide, tall = pic.width / s, pic.height / s
        mask = Image.new("L", pic.size)             # its corners are cut out
        mask.putdata([0 if v == panel.CLEAR else 255 for v in pic.getdata()])
        img.paste(pic, (round((right - wide) * s), round((bottom - tall) * s)), mask)
        return right - wide, bottom - tall, {n: tuple(v / s for v in at) for n, at in spots.items()}

    # the top: which tutorial, how far through, and the way out
    text(16, 26, l.mode if isinstance(l, Steps) else f"{l.mode} tutorial", "semi", 15, INK)
    for i in range(len(l.steps)):
        at = W / 2 + (i - (len(l.steps) - 1) / 2) * 20
        r = 5 if i == l.at else 3.5
        d.ellipse(p(at - r, 26 - r, at + r, 26 + r), fill=HOT if i == l.at else GOOD if l.steps[i][0] in l.done else EDGE)
    if name != "end":
        text(W - 16, 26, "Close" if isinstance(l, Steps) else "Skip tutorial", "text", 13, INK if hover in ("close", "close it") else SOFT, "rm")
        spot("close it" if isinstance(l, Steps) else "close", W - 110, 10, W - 8, 42)

    # the pretend game
    d.rounded_rectangle(p(*SCENE), 9 * s, fill=SKY)
    guard, doors_ = l.mode == "Guard", isinstance(l, Steps)
    if name == "end":
        d.ellipse(p(W / 2 - 46, 145, W / 2 + 46, 237), fill="#1e9e54")
        glyph(d, p(W / 2, 191), "\ue73e", 46 * s, "white", "#1e9e54")
    elif isinstance(l, Moved):
        hud(l, d, p, s, text, spot, button, ring)
    elif doors_:
        station(l, d, p, s, text, spot, button, ring)
    elif guard:
        d.rectangle(p(x0 + 9, y0 + 190, x1 - 9, y1 - 9), fill="#1f2b3a")       # the floor
        for i in range(4):                          # carriage windows
            d.rounded_rectangle(p(x0 + 24 + i * 130, y0 + 30, x0 + 134 + i * 130, y0 + 120), 10 * s, fill="#6f93b3" if i % 2 else "#7da0bf")
    else:
        mid, line = (x0 + x1) / 2 - 90, y0 + 110    # the track ahead
        d.rectangle(p(x0 + 9, line, x1 - 9, y1 - 9), fill="#33462f")
        for side in (-1, 1):
            d.line(p(mid + side * 3, line, mid + side * 130, y1 - 48), fill="#aab2bd", width=round(3 * s))
        go = (FULL - l.miles) * 40 % 1 if name == "drive" else 0
        for i in range(8):
            f = ((i + go) / 8) ** 2
            y = line + f * (y1 - 48 - line)
            d.line(p(mid - 6 - 150 * f, y, mid + 6 + 150 * f, y), fill="#6b5a45", width=max(1, round((1 + 6 * f) * s)))
        d.rounded_rectangle(p(x0, y1 - 48, x1, y1), 9 * s, fill="#1a1d26")

    if name == "panel":
        at = paste(panel.render("IDLE", "Check tickets", ["Leaton in about 2 min"], .35, .8 * s), x1 - 12, y1 - 12, .8)
        c = at[2]["settings"]
        box = at[0] + c[0], at[1] + c[1], at[0] + c[2], at[1] + c[3]
        ring(*box)
        spot("cog", *box)
    elif name == "scroll":
        a, t, b = x0 + 90, y0 + 16, x1 - 90
        d.rounded_rectangle(p(a, t, b, y1 - 16), 8 * s, fill="#222533")
        text(a + 16, t + 22, "2K58 to Hawley", "semi", 14, INK)
        text(b - 16, t + 22, f"{len(l.read)} of {len(STOPS)} read", "semi", 13, GOOD if ticked else "#ffc861", "rm")
        for i in range(ROWS):
            n, y = l.top + i, t + 62 + i * 42
            d.line(p(a + 24, y - 21, a + 24, y + 21), fill=EDGE, width=round(3 * s))
            d.ellipse(p(a + 18, y - 6, a + 30, y + 6), fill=STRIPE)
            text(a + 44, y, STOPS[n], "semi", 15, INK)
            text(b - 74, y, f"14:{20 + n * 6}", "text", 14, SOFT, "rm")
        for what, way, y in (("up", -1, t + 82), ("down", 1, t + 168)):
            button(what, "", b - 48, y - 18, b - 14, y + 18, QUIET)
            d.polygon(p(b - 38, y - 5 * way, b - 24, y - 5 * way, b - 31, y + 6 * way), fill=INK)
        if l.top < len(STOPS) - ROWS:
            ring(b - 48, t + 150, b - 14, t + 186)
    elif name in ("valid", "invalid", "doors"):
        wrong, doors = name == "invalid", name == "doors"
        if not ticked:
            a, t, b, e = x0 + 18, y0 + 14, x0 + 258, y0 + 176
            d.rounded_rectangle(p(a, t, b, e), 7 * s, fill=PAPER)
            d.rectangle(p(a, t + 12, b, t + 34), fill=STRIPE)
            text(a + 12, t + 23, "Off-Peak Single", "semi", 13, WRITING)
            for i, (what, value) in enumerate((("From", "Leaton"), ("To", "Hawley" if wrong else "Worham"), ("Valid on", f"{datetime.now():%d %b %Y}"))):
                y = t + 56 + i * 38
                text(a + 12, y - 8, what, "text", 11, "#7a6a55")
                text(a + 12, y + 8, value, "bold", 15, WRITING)
            if wrong:
                n = 3 if blink else 0
                d.rounded_rectangle(p(a + 5 - n, t + 76 - n, a + 120 + n, t + 121 + n), 3 * s, outline="#a020ff", width=round(4 * s))
            made = panel.render("STOP", "GUARDING", ["Cancel the ticket, watch the doors"], None, .68 * s) if doors else panel.render(
                "INVALID", "INVALID", ["To: not on this train"], None, .68 * s) if wrong else panel.render(
                "VALID", "VALID", [], None, .68 * s, trip=("Leaton", "Worham", "Off-Peak Single"))
            paste(made, x1 - 10, y1 - 60, .68)
            y = y1 - 40
            button("Q", "Cancel", W / 2 - 118, y, W / 2 - 6, y + 28, "#4a5063", key="Q")
            button("E", "Reject" if wrong else "Accept", W / 2 + 6, y, W / 2 + 118, y + 28, "#c0303a" if wrong else "#1e8a4c", key="E")
            ring(*((W / 2 - 118, y, W / 2 - 6, y + 28) if doors else (W / 2 + 6, y, W / 2 + 118, y + 28)))
            if doors:
                d.rounded_rectangle(p(*SCENE), 9 * s, outline="#ff1f2d" if blink else "#a3101a", width=round(5 * s))
        else:
            glyph(d, p(W / 2, y0 + 130), "\ue711" if wrong else "\ue73e", 60 * s, "#ff8a8f" if wrong else GOOD, SKY)
            text(W / 2, y0 + 196, {"valid": "Accepted", "invalid": "Rejected", "doors": "Ticket cancelled"}[name], "semi", 17, INK, "mm")
    elif name == "drive":
        if ticked:
            paste(driver.card(card("stop", l.miles, l.settings["driver_near"]), .72 * s), x1 - 10, y1 - 58, .72)
        text(x0 + 16, y1 - 24, f"Leaton  {l.miles:.2f} miles", "semi", 14, INK)
        box = x1 - 170, y1 - 40, x1 - 14, y1 - 8
        button("drive", "At the station" if not l.miles else "Hold to drive", *box, "#1e8a4c" if l.miles else QUIET)
        ring(*box)
    elif name == "cards":
        paste(driver.card(card(l.card, .25, .4), .72 * s), x1 - 10, y1 - 58, .72)
        for i, (what, say, ink) in enumerate(CARDS):
            a = x0 + 14 + i * 176
            button(f"card {what}", say, a, y1 - 40, a + 168, y1 - 8, ink, BG)
            if what not in l.seen:
                ring(a, y1 - 40, a + 168, y1 - 8)
    elif name == "near":
        near = l.settings["driver_near"]
        paste(driver.card(card("stop", near, near), .72 * s), x1 - 10, y1 - 58, .72)
        each = (x1 - x0 - 20) / len(l.settings.NEAR)
        for i, v in enumerate(l.settings.NEAR):
            a = x0 + 10 + i * each
            button(f"near {v}", f"{v:g}", a + 3, y1 - 40, a + each - 3, y1 - 8, HOT if v == near else QUIET)
    elif name == "switch":
        box = x1 - 118, y1 - 90, x1 - 14, y1 - 60
        button("chip", "Driver     ", *box, BG, SOFT)
        glyph(d, p(x1 - 38, y1 - 75), "\ue8ab", 13 * s, SOFT, BG)
        ring(*box)

    # what to do, or how it went
    text(16, 358, title, "semi", 20, INK)
    if doors_:
        if l.nudge or l.said:
            glyph(d, p(25, 384), "\ue7ba" if l.nudge else "\ue73e", 14 * s, "#ffc861" if l.nudge else GOOD, BG)
            text(40, 384, l.nudge or l.said, "semi", 13.5, "#ffc861" if l.nudge else GOOD)
    if ticked:
        glyph(d, p(25, 392), "\ue73e", 15 * s, GOOD, BG)
    f = font("text", 14.5 * s)
    for i, bit in enumerate(panel.wrap(after if ticked else todo, f, (W - (56 if ticked else 32)) * s)[:3]):
        text(42 if ticked else 16, (410 if doors_ else 392) + i * 21, bit, "text", 14.5, GOOD if ticked else SOFT)
    if doors_:
        if l.at:
            button("again", "Start again", 16, H - 48, 130, H - 14, QUIET)
    elif l.at:
        button("back", "Back", 16, H - 48, 100, H - 14, QUIET)
    last, ready = name == "end", ticked or name == "end"
    button("next", "Done" if doors_ and last else "Start" if last else "Next" if ready else "Skip this step", W - (146 if ready else 156), H - 48, W - 16, H - 14, HOT if ready else QUIET, "white" if ready else SOFT)
    if last and isinstance(l, Moved):
        button("fix", "Fix mine", W / 2 - 70, H - 48, W / 2 + 70, H - 14, HOT)
    if last and guard:
        button("how", "How to guard a train", W / 2 - 100, H - 48, W / 2 + 100, H - 14, QUIET)
    d.rectangle((0, 0, img.width - 1, img.height - 1), outline=EDGE, width=round(s))
    return img.resize((round(W * z), round(H * z)), Image.LANCZOS), hot


def hud(l, d, p, s, text, spot, button, ring):
    """The pretend game with its points moved, for the guide to putting the boxes right."""
    x0, y0, x1, y1 = SCENE
    now, fixed = l.name, l.past("box")

    def at(box):
        return x0 + box[0], y0 + box[1], x0 + box[2], y0 + box[3]
    if now in ("debug", "over"):                        # the window behind the cog
        d.rounded_rectangle(p(x0 + 40, y0 + 24, x1 - 40, y1 - 24), 9 * s, fill="#0f1117")
        d.rounded_rectangle(p(x0 + 40, y0 + 24, x0 + 170, y1 - 24), 9 * s, fill="#14161e")
        for i, name in enumerate(("Tickets", "Journeys", "Timings", "Tutorials", "Debug", "Settings")):
            box = x0 + 50, y0 + 36 + i * 35, x0 + 160, y0 + 65 + i * 35
            here = name == "Debug" and now == "over"
            button("debug" if name == "Debug" else f"page {name}", name, *box, "#2a2450" if here else "#14161e", INK if here else SOFT)
            if name == "Debug" and now == "debug":
                ring(*box)
        if now == "over":
            text(x0 + 192, y0 + 54, "See what it sees", "semi", 16, INK)
            text(x0 + 192, y0 + 80, "Shows where it's looking, over the game.", "text", 13, SOFT)
            box = x0 + 192, y0 + 100, x0 + 362, y0 + 132
            button("over", "Show it over the game", *box, HOT, "white")
            ring(*box)
        return
    # the game, with the things it reads
    d.rectangle(p(x0 + 9, y0 + 200, x1 - 9, y1 - 9), fill="#1f2b3a")
    a, t, b, e = at(NOW)
    d.rounded_rectangle(p(a, t, b, e), 12 * s, fill="#10131a")
    d.ellipse(p(a + 9, t + 6, a + 23, t + 20), fill="#d9a441")
    text(a + 32, (t + e) / 2, "1,786", "bold", 15, INK)
    if now == "map":
        for name, *box in PLACES:
            box, gone = at(box), name == "Points"
            d.rounded_rectangle(p(*box), 4 * s, outline="#ff8a8f" if gone else GOOD, width=round(2.5 * s))
            text((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, name, "semi", 12, "#ff8a8f" if gone else GOOD, "mm")
            spot("map" if gone else f"part {name}", *box)
            if gone:
                ring(*box)
        return
    if now == "box":                                    # the dark sheet you draw on
        d.rounded_rectangle(p(*SCENE), 9 * s, fill="#10151d")
        d.rounded_rectangle(p(a, t, b, e), 12 * s, fill="#262c38")
        d.ellipse(p(a + 9, t + 6, a + 23, t + 20), fill="#d9a441")
        text(a + 32, (t + e) / 2, "1,786", "bold", 15, INK)
        text((x0 + x1) / 2, y0 + 150, "Draw a box round your points", "semi", 17, INK, "mm")
        if l.rect:
            d.rectangle(p(*at(l.rect)), outline="white", width=round(2.5 * s))
        spot("sheet", *SCENE)
        return
    picked = l.past("pick")
    if picked:
        d.rounded_rectangle(p(*at((56, 60, 158, 94) if fixed else PLACES[5][1:])), 4 * s, outline=GOOD if fixed else "#ff8a8f", width=round(2.5 * s))
    # the bar you get over the game
    l_, top, r_ = x0 + 14, y0 + 128, x1 - 14
    d.rounded_rectangle(p(l_, top, r_, top + 104), 8 * s, fill="#1e212b")
    text(l_ + 12, top + 20, "Checking: Points" if picked else "Checking: Timetable", "semi", 13, INK)
    for what, say, x, wide in (("draw", "Draw it", r_ - 222, 66), ("back", "Put back", r_ - 150, 72), ("finish", "Done", r_ - 72, 62)):
        box = x, top + 8, x + wide, top + 32
        button(what if what != "back" else "part back", say, *box, HOT if what == "draw" else "#343948", size=12)
        if what == now:
            ring(*box)
    each = (r_ - l_ - 16) / len(PLACES)
    for i, (name, *_) in enumerate(PLACES):
        box = l_ + 8 + i * each + 2, top + 42, l_ + 8 + (i + 1) * each - 2, top + 68
        lit = name == ("Points" if picked else "Timetable")
        button("pick" if name == "Points" else f"part {name}", name, *box, HOT if lit else "#343948", size=11.5)
        if name == "Points" and now == "pick":
            ring(*box)
    said, ink = ("Got it. It'll use that from now on.", GOOD) if fixed else ("Can't read your points here. Press Draw it.", "#ff8a8f") if picked else ("Working: it has read all 8 stops.", GOOD)
    text(l_ + 12, top + 86, said, "text", 13, ink)


def station(l, d, p, s, text, spot, button, ring):
    """The pretend train at a platform, for the guarding tutorial."""
    x0, y0, x1, y1 = SCENE
    now = l.name
    gone = (l.age / AWAY) ** 2 * 620 if now == "stay" else 0     # you're on the train, so it's the platform that goes
    base, floor = y0 + 142, y0 + 206                # the bottom of the train, and of the platform
    d.rectangle(p(x0, base, x1, floor), fill="#1b222c")
    if gone < x1 - x0:
        d.rectangle(p(x0, base, x1 - gone, floor), fill="#59616e")
        d.rectangle(p(x0, base + 4, x1 - gone, base + 8), fill="#ffd24a")
    d.rectangle(p(x0, y0 + 22, x1, base), fill="#cfd5de")
    d.rectangle(p(x0, y0 + 108, x1, y0 + 122), fill="#7c5cff")
    # everyone else's doors, with the orange lights over them
    shut = 1.0
    if now == "close":
        shut = max(0.0, 1 - l.age)
    for i, lit in enumerate(l.lit()):
        a = x0 + 34 + i * 128
        d.rounded_rectangle(p(a + 62, y0 + 46, a + 116, y0 + 92), 6 * s, fill="#3b4c61")
        open_ = 1 - shut if now == "close" else max(0.0, min(1.0, (SLOW[i] - l.age) / .8)) if now == "lights" else 0
        d.rectangle(p(a, y0 + 42, a + 48, base), fill="#20262f")
        for side in (0, 1):                         # they slide apart
            left = a - 22 * open_ if not side else a + 24 + 22 * open_
            d.rectangle(p(left, y0 + 42, left + 23, base), fill="#8d97a6")
            d.rectangle(p(left + 5, y0 + 52, left + 18, y0 + 88), fill="#3b4c61")
        d.ellipse(p(a + 17, y0 + 25, a + 31, y0 + 39), fill="#ff9d1e" if lit else "#6a5a48", outline="#fff0c8" if lit else None, width=round(2 * s))

    def person(x, y, coat, big=1.0):
        d.rounded_rectangle(p(x - 8 * big, y - 30 * big, x + 8 * big, y), 5 * s, fill=coat)
        d.ellipse(p(x - 6 * big, y - 43 * big, x + 6 * big, y - 31 * big), fill="#e8c39e")
    if not l.past("close"):                         # waiting, then getting on one after another
        for i, coat in enumerate(("#c0504d", "#4f81bd", "#9bbb59", "#8064a2", "#c98b3c")):
            door, start = x0 + 58 + (i % 3) * 128, x0 + 96 + i * 62
            f = max(0.0, min(1.0, (l.age - .5 - i * .45) / 1.5)) if now == "close" else 0
            if f < 1:
                person(start + (door - start) * f, base + 46 - 40 * f, coat)
    # your own door, and you
    a, mine = x0 + 440, l.past("local") and not l.past("shut")
    d.rectangle(p(a, y0 + 42, a + 34, base), fill="#20262f" if mine else "#8d97a6")
    if not mine:
        d.rectangle(p(a + 7, y0 + 50, a + 27, y0 + 92), fill="#20262f")
    text(a + 17, y0 + 32, "YOU", "bold", 10, "#3a4252", "mm")
    if now == "walk":                               # further down the train, seen through its windows
        f = min(1.0, l.age / WALK) if l.going else 0
        x = x0 + 34 + 128 + 89 + (a + 17 - x0 - 34 - 128 - 89) * f
        for l_, r in [(x0 + 34 + i * 128 + 62, x0 + 34 + i * 128 + 116) for i in range(3)] + [(a + 7, a + 27)]:
            if l_ + 7 < x < r - 7:
                d.ellipse(p(x - 7, y0 + 56, x + 7, y0 + 70), fill="#e8c39e")
                d.rectangle(p(x - 8 if x - 8 > l_ else l_, y0 + 71, min(r, x + 8), y0 + 92), fill="#ff7a1a")
    outside = l.past("out") and not l.past("in")
    if outside:
        x, y = a + 17, base + 50
        person(x, y, "#ff7a1a", 1.15)
        box = x - 18, y - 54, x + 18, y + 4
    elif now == "walk":
        box = a - 1, y0 + 42, a + 35, base
        if not l.going:
            ring(*box)
            text(a - 10, base + 20, "Walk here", "semi", 13, "#ffd24a", "rm")
    else:
        d.ellipse(p(a + 10, y0 + 56, a + 24, y0 + 70), fill="#e8c39e")
        d.rounded_rectangle(p(a + 8, y0 + 71, a + 26, base - 2 if mine else y0 + 92), 4 * s, fill="#ff7a1a")
        box = a - 1, y0 + 42, a + 35, base
    spot("you", *box)
    if now in ("out", "in"):
        ring(*box)
        text(a - 10, (box[1] + box[3]) / 2 if outside else base + 20, "Step in" if outside else "Step out", "semi", 13, "#ffd24a", "rm")
    if now == "look":
        for what, x, say in (("left", x0 + 8, "\u2039 Left"), ("right", x1 - 66, "Right \u203a")):
            seen = what in l.looked
            button(what, "Clear" if seen else say, x, y0 + 172, x + 58, y0 + 200, "#1e9e54" if seen else BG)
            if not seen:
                ring(x, y0 + 172, x + 58, y0 + 200)
    if now == "lights":
        at = x0 + 154, y0 + 160, x0 + 254, y0 + 190
        button("lights", "All out", *at, BG)
        if not any(l.lit()):
            ring(*at)
    # the guard panel
    d.rectangle(p(x0, floor, x1, y1), fill="#1a1d26")
    each = (x1 - x0 - 12) / len(PANEL)
    for i, (what, say) in enumerate(PANEL):
        box = x0 + 6 + i * each + 4, floor + 18, x0 + 6 + (i + 1) * each - 4, y1 - 16
        button(what, say, *box, "#2f6fb5" if what == "unlock" and l.past("unlock") else "#343a4b" if l.past("unlock") or what == "unlock" == now else "#22252f",
               INK if l.past("unlock") or what == "unlock" == now else FAINT)
        if what == now or what == "local" and now == "shut":
            if now != "close" or l.age >= BOARD:
                ring(*box)


def lesson(mode, settings):
    """mode: Guard, Driver, How to guard, or MOVED_."""
    return Lesson(mode, settings) if mode in settings.MODES else Moved(settings) if mode == MOVED_ else Doors(settings)


class Tutorial:
    """The window. It can be dragged about, and never takes focus from the game."""

    def __init__(self, root, settings):
        self.root, self.settings, self.win, self.away, self.fix = root, settings, None, False, None     # away: there's a real ticket to look at

    def show(self, mode, game):
        """mode: Guard, Driver, How to guard, or MOVED_."""
        self.close()
        x0, y0, x1, y1 = game
        self.k = max(.6, (y1 - y0) / 1080)
        self.z = self.k * system.sharp()
        self.lesson = lesson(mode, self.settings)
        w = self.win = tk.Toplevel(self.root, bg=BG)
        w.overrideredirect(True)
        w.geometry("10x10+-9000+-9000")
        self.face = tk.Label(w, bd=0, highlightthickness=0, bg=BG)
        self.face.pack(fill="both", expand=True)
        self.h = system.float_window(w, hidden=True)
        self.size = round(W * self.k), round(H * self.k)
        self.at = [(x0 + x1 - self.size[0]) // 2, y0 + round((y1 - y0 - self.size[1]) * .4)]
        for ev, do in (("<Button-1>", self._down), ("<B1-Motion>", self._drag), ("<ButtonRelease-1>", self._up), ("<Motion>", self._move),
                       ("<MouseWheel>", lambda e: self.lesson.scroll(-1 if e.delta > 0 else 1))):
            self.face.bind(ev, do)
        self.hot, self.hover, self.pressed, self.grip, self.shown, self.placed = {}, None, None, None, None, None
        self.keys, self.last = {"E": True, "Q": True}, time.monotonic()     # a key already down doesn't count
        self._tick(w)

    def close(self):
        if self.win:
            self.win.destroy()
            self.win = None

    def finish(self):
        """Finished or skipped: either way it doesn't come up by itself again."""
        if self.lesson.mode in self.settings.MODES:
            self.settings.set("taught_" + self.lesson.mode.lower(), True)
        self.close()
        system.back_to_game()

    def _under(self, e):
        n = system.sharp()
        return next((name for name, (l, t, r, b) in self.hot.items() if l <= e.x * n <= r and t <= e.y * n <= b), None)

    def _down(self, e):
        self.pressed = self._under(e)
        self._sheet(e, "down")
        self.grip = None if self.pressed else (e.x_root - self.at[0], e.y_root - self.at[1])

    def _sheet(self, e, how):
        """Drawing on the pretend game."""
        if self.pressed == "sheet":
            self.lesson.drag(e.x / self.k - SCENE[0], e.y / self.k - SCENE[1], how)

    def _drag(self, e):
        self._sheet(e, "move")
        if self.grip:
            self.at = [e.x_root - self.grip[0], e.y_root - self.grip[1]]

    def _up(self, e):
        self._sheet(e, "up")
        name, self.pressed, self.grip = self.pressed, None, None
        if not name or name != self._under(e):
            return
        if name == "fix":                               # the real thing
            self.finish()
            if self.fix:
                self.fix()
        elif name == "sheet":
            pass
        elif name == "how":                           # straight on to the full guarding tutorial
            self.settings.set("taught_guard", True)
            self.lesson = Doors(self.settings)
        elif self.lesson.press(name):
            self.finish()

    def _move(self, e):
        self.hover = self._under(e)
        self.face.config(cursor="hand2" if self.hover else "arrow")

    def _tick(self, win):
        if self.win is not win:                     # closed, or opened again
            return
        now, l = time.monotonic(), self.lesson
        for name, key in (("E", system.E), ("Q", system.Q)):
            down = system.held(key)
            if down and not self.keys[name] and not self.away:
                l.key(name)
            self.keys[name] = down
        if self.pressed == "drive":
            l.drive(min(.1, now - self.last))
        if not self.away:
            l.wait(min(.1, now - self.last))
        self.last = now
        place = (-9000, -9000) if self.away else tuple(self.at)
        if place != self.placed:
            self.placed = place
            system.place(self.h, *place, *self.size)
        blink = int(now / .45) % 2 == 0
        look = l.mode, l.moving(), getattr(l, "rect", None), getattr(l, "nudge", ""), len(getattr(l, "looked", ())), l.at, l.ticked, l.top, round(l.miles, 3), l.card, len(l.seen), l.settings["driver_near"], self.hover, blink and not l.ticked
        if look != self.shown and not self.away:
            self.shown = look
            pic, self.hot = draw(l, self.z, self.hover, look[-1])
            system.show(self.face, self.h, pic, panel.CLEAR)
        win.after(30, self._tick, win)

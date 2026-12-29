"""The starting window: a ticket that gets stamped once everything's ready.

The .exe shows splash.png while it unpacks, then this window takes its place, looking the same but with buttons
that work. If you change how it looks, run "python boot.py" to draw splash.png again.
"""
import math
import queue
import threading
import time
import tkinter as tk
import webbrowser

from PIL import Image, ImageDraw, ImageFont, ImageTk

import news
import system
from paths import ASSETS
from version import VERSION

W, H = 720, 400
TOP, LOW, TEAR = 74, 352, 462                       # the orange bands, and where the stub tears off
ORANGE, DEEP, PAPER, LINE, INK, SOFT = "#f26a12", "#c94f04", "#f6efda", "#eadfbf", "#231a12", "#7a6a55"
GREEN, CLEAR = "#1d9a57", "#ff00ff"                 # Windows makes the last one see-through
BAR = 28, 318, 434, 328
STATUS = 28, 306
STAY = 7                                            # seconds it stays once ready, for the buttons
BUTTONS = (("report", "Report a problem", (486, 278, 696, 316), INK, "#ffffff"),
           ("github", "GitHub", (586, 361, 696, 391), DEEP, "#ffffff"),
           ("news", "What's new", (466, 361, 576, 391), DEEP, "#ffffff"))


def _font(face, size):
    path, index = system.FACES[face]
    return ImageFont.truetype(path, round(size), index=index)


def picture(k=1.0):
    """The ticket, without anything that changes."""
    z = 3 * k
    im = Image.new("RGB", (round(W * z), round(H * z)), PAPER)
    d = ImageDraw.Draw(im)
    s = lambda *v: tuple(round(n * z) for n in v)

    def text(x, y, say, face, size, ink, anchor="ls"):
        d.text(s(x, y), say, font=_font(face, size * z), fill=ink, anchor=anchor)
    # the fine wavy lines real tickets have, so they can't be copied
    for y in range(TOP - 8, LOW + 16, 9):
        d.line([s(x, y + 3.2 * math.sin(x / 17 + y / 31)) for x in range(-4, W + 8, 4)], fill=LINE, width=round(1.3 * z))
    d.rectangle(s(0, 0, W, TOP), fill=ORANGE)
    d.rectangle(s(0, LOW, W, H), fill=ORANGE)
    text(28, 49, "Ticket checker", "bold", 34, INK)
    text(486, 34, "Unofficial fan project.", "semi", 13, INK)
    text(486, 53, "Use at your own risk.", "semi", 13, INK)
    logo = Image.open(ASSETS / "logo.png").convert("RGBA")
    logo.thumbnail(s(104, 104), Image.LANCZOS)
    im.paste(logo, s(28, 104), logo)
    for y, name, value in ((120, "Valid for", "British Railway guards"), (166, "Issued by", "Kieranl29 Productions"),
                           (212, "Route", "Any permitted")):
        text(152, y, name, "text", 12, SOFT)
        text(152, y + 20, value, "semi", 17, INK)
    text(28, 379, "It only reads your screen. It never touches the game's files.", "text", 12.5, INK)
    # the stub
    text(486, 112, "Something wrong?", "bold", 20, INK)
    for i, line in enumerate(("Tell me, and add a picture.", "Seeing what you saw is the", "quickest way for me to fix it.")):
        text(486, 142 + i * 22, line, "text", 15, INK)
    for i, line in enumerate(("Hide the chat and other", "players' names first.")):
        text(486, 220 + i * 18, line, "text", 12.5, SOFT)
    for y in range(TOP + 14, LOW - 8, 12):
        d.ellipse(s(TEAR - 2, y, TEAR + 2, y + 4), fill="#b9a987")
    im = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
    cut = Image.new("L", (round(W * z), round(H * z)), 0)
    c = ImageDraw.Draw(cut)
    c.rounded_rectangle((0, 0, cut.width - 1, cut.height - 1), round(14 * z), fill=255)
    for y in (0, H):
        c.ellipse(s(TEAR - 11, y - 11, TEAR + 11, y + 11), fill=0)
    cut = cut.resize(im.size, Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
    out = Image.new("RGBA", im.size)
    out.paste(im, (0, 0), cut)
    return out


def stamp(size):
    """The VALID stamp. size is 1 when it has landed."""
    z = 3 * size
    im = Image.new("RGBA", (round(210 * z), round(120 * z)))
    d = ImageDraw.Draw(im)
    ink = (29, 154, 87, 235)
    d.rounded_rectangle((8 * z, 28 * z, 202 * z, 92 * z), 10 * z, outline=ink, width=round(4.5 * z))
    d.text((105 * z, 60 * z), "VALID", font=_font("bold", 46 * z), fill=ink, anchor="mm")
    return im.rotate(9, Image.BICUBIC).resize((round(210 * size), round(120 * size)), Image.LANCZOS)


def button(size, back, hot):
    """A rounded button's background."""
    im = Image.new("RGBA", (size[0] * 3, size[1] * 3))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 21, fill=back)
    if hot:
        im = Image.blend(im, Image.new("RGBA", im.size, "white"), .16) if back == INK else Image.blend(im, Image.new("RGBA", im.size, "black"), .18)
        cut = Image.new("L", im.size)
        ImageDraw.Draw(cut).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 21, fill=255)
        im.putalpha(cut)
    return im.resize(size, Image.LANCZOS)


class Boot:
    """The window. Everything here is for the main thread, except say()."""

    def __init__(self, at=None):
        self.root = tk.Tk()
        self.root.withdraw()
        w = self.win = tk.Toplevel(self.root, bg=CLEAR)
        w.withdraw()
        w.overrideredirect(True)
        k = self.k = w.winfo_fpixels("1i") / 96
        self.words, self.part, self.shown = queue.Queue(), .04, 0.0
        self.over, self.left, self.landed, self.wanted, self.news = None, None, 0, False, None
        s = self.s = lambda *v: tuple(round(n * k) for n in v)
        c = self.c = tk.Canvas(w, width=round(W * k), height=round(H * k), bg=CLEAR, bd=0, highlightthickness=0)
        c.pack()
        self.pics = {"back": ImageTk.PhotoImage(picture(k), master=w)}
        c.create_image(0, 0, image=self.pics["back"], anchor="nw")
        ui = lambda face, px: (system.ui(face, 0)[0], -round(px * k))
        self.status = c.create_text(*s(*STATUS), text="Starting...", anchor="sw", fill=INK, font=ui("semi", 15))
        l, t, r, b = BAR
        c.create_rectangle(*s(l, t, r, b), fill="#e0d3ae", outline="")
        self.bar = c.create_rectangle(*s(l, t, l, b), fill=ORANGE, outline="")
        c.create_text(*s(434, 306), text=f"v{VERSION}", anchor="se", fill=SOFT, font=ui("semi", 13))
        for name, say, (l, t, r, b), back, ink in BUTTONS:
            for hot in (False, True):
                self.pics[name, hot] = ImageTk.PhotoImage(button(s(r - l, b - t), back, hot), master=w)
            c.create_image(*s(l, t), image=self.pics[name, False], anchor="nw", tags=(name, name + "_back"))
            c.create_text(*s((l + r) / 2, (t + b) / 2), text=say, fill=ink, font=ui("semi", 14 if name == "report" else 13), tags=name)
        c.create_text(*s(W - 20, 18), text="\u2715", fill=INK, font=ui("text", 14), tags="close")
        for name in ("report", "github", "news", "close"):
            c.tag_bind(name, "<Button-1>", lambda e, n=name: self._click(n))
            c.tag_bind(name, "<Enter>", lambda e, n=name: self._hot(n, True))
            c.tag_bind(name, "<Leave>", lambda e, n=name: self._hot(n, False))
        self.at = at or ((w.winfo_screenwidth() - round(W * k)) // 2, (w.winfo_screenheight() - round(H * k)) // 2)
        w.geometry(f"{round(W * k)}x{round(H * k)}+{self.at[0]}+{self.at[1]}")
        self.h = system.float_window(w, clear=CLEAR)
        w.deiconify()
        w.lift()
        w.update()
        self._tick()

    @property
    def open(self):
        return self.win is not None

    def _hot(self, name, on):
        self.c.config(cursor="hand2" if on else "")
        if name != "close":
            self.c.itemconfig(name + "_back", image=self.pics[name, on])

    def _click(self, name):
        if name == "report":
            news.report()
        elif name == "github":
            webbrowser.open(news.HOME)
        elif name == "news":
            if self.news:
                self.news()
                self.close()
            else:                                       # not loaded yet: it opens as soon as it is
                self.wanted = True
        else:
            self.close()

    def say(self, text=None, part=None):
        """What it's doing, and how far along from 0 to 1. Fine from any thread."""
        self.words.put((text, part))

    def _tick(self):
        if not self.win:
            return
        while not self.words.empty():
            text, part = self.words.get()
            if text:
                self.c.itemconfig(self.status, text=text)
            self.part = self.part if part is None else part
        if self.shown != self.part:
            self.shown += (self.part - self.shown) * .25 if abs(self.part - self.shown) > .003 else self.part - self.shown
            l, t, r, b = BAR
            self.c.coords(self.bar, *self.s(l, t, l + (r - l) * self.shown, b))
        now = time.monotonic()
        if self.left is not None:
            if self.landed < 5 and self.shown > .97:    # the stamp comes down
                self.landed += 1
                self.pics["stamp"] = ImageTk.PhotoImage(stamp((1.6 - .14 * self.landed) * self.k), master=self.win)
                self.c.delete("stamp")
                self.c.create_image(*self.s(364, 234), image=self.pics["stamp"], tags="stamp")
            x, y = self.win.winfo_pointerxy()
            x, y = x - self.win.winfo_rootx(), y - self.win.winfo_rooty()
            if 0 <= x < W * self.k and 0 <= y < H * self.k:
                self.left = max(self.left, now + 2)     # not while you're on it
            if now > self.left:
                self.close()
                return
        self.win.after(33, self._tick)

    def wait(self, work):
        """Do something on another thread, keeping the window alive. Returns what it returned."""
        got = []

        def go():
            try:
                got.append((work(), None))
            except BaseException as e:
                got.append((None, e))
        threading.Thread(target=go, daemon=True).start()
        while not got:
            self.root.update()
            time.sleep(.01)
        if got[0][1]:
            raise got[0][1]
        return got[0][0]

    def ready(self, show):
        """Everything's up. show: opens the Changelog tab."""
        self.news = show
        if self.wanted:
            show()
            self.close()
            return
        self.say("Ready. Open a passenger's ticket.", 1)
        self.left = time.monotonic() + STAY

    def close(self):
        if self.win:
            self.win.destroy()
            self.win = None


if __name__ == "__main__":
    picture().save(ASSETS / "splash.png", optimize=True)

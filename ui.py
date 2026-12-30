"""The building blocks of the window: rounded buttons and cards, switches, and the menu down the side."""
import tkinter as tk
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageFont, ImageTk

import icons
import system

PAGE, SIDE, CARD, RAISED = "#0f1117", "#14161e", "#191c26", "#2a2e3c"
INK, SOFT, HOT, HOT_SOFT = "#f3f5fa", "#98a0b4", "#7c5cff", "#2a2450"
GOOD, BAD, SOSO = "#7fe0a3", "#ff8a8f", "#ffc861"
_fonts = {}


def font(face, size):
    key = face, int(size)
    if key not in _fonts:
        path, index = system.FACES[face]
        _fonts[key] = ImageFont.truetype(path, int(size), index=index)
    return _fonts[key]


def glyph(d, at, sign, size, ink, back):
    if "icon" in system.FACES:
        d.text(at, sign, font=font("icon", size), fill=ink, anchor="mm")
    else:
        icons.draw(d, at, sign, size, ink, back)


def lighter(colour, by=16):
    return "#%02x%02x%02x" % tuple(min(255, int(colour[i:i + 2], 16) + by) for i in (1, 3, 5))


def rounded(w, h, r, fill, back):
    """A filled box with smooth round corners."""
    img = Image.new("RGB", (max(1, w), max(1, h)), fill)
    r = min(r, w // 2, h // 2)
    if r > 0:
        ball = Image.new("L", (r * 8, r * 8))
        ImageDraw.Draw(ball).ellipse((0, 0, r * 8 - 1, r * 8 - 1), fill=255)
        ball = ball.resize((r * 2, r * 2), Image.LANCZOS)
        for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
            bit = Image.new("RGB", (r, r), back)
            bit.paste(fill, (0, 0, r, r), ball.crop((x * r, y * r, x * r + r, y * r + r)))
            img.paste(bit, (x * (w - r), y * (h - r)))
    return img


class Button(tk.Label):
    """A rounded button. Change it like any label: config(text=, bg=, fg=)."""

    def __init__(self, parent, text="", do=None, bg=RAISED, fg=INK, size=10, padx=14, pady=6, radius=8):
        self.back, self.fill, self.said, self.over = parent.cget("bg"), bg, text, False
        self.pad, self.radius, self.drawn = (padx, pady), radius, None
        self.f = tkfont.Font(root=parent, font=system.ui("semi", size))
        super().__init__(parent, text=text, bg=self.back, fg=fg, font=self.f, compound="center", bd=0, padx=0, pady=0, cursor="hand2")
        self._paint()
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        if do:
            self.bind("<Button-1>", lambda e: do())

    def _hover(self, over):
        self.over = over
        self._paint()

    def _paint(self):
        size = self.f.measure(self.said) + 2 * self.pad[0], self.f.metrics("linespace") + 2 * self.pad[1]
        want = size, self.fill, self.over
        if want != self.drawn:
            self.drawn = want
            self.pic = ImageTk.PhotoImage(rounded(*size, self.radius, lighter(self.fill) if self.over else self.fill, self.back), master=self)
            super().configure(image=self.pic)

    def configure(self, cnf=None, **kw):
        if "bg" in kw:
            self.fill = kw.pop("bg")
        self.said = kw.get("text", self.said)
        out = super().configure(cnf, **kw) if cnf or kw else None
        self._paint()
        return out

    config = configure


class Card(tk.Frame):
    """A rounded box. Put things in .body."""

    def __init__(self, parent, pad=(16, 14), fill=CARD):
        back = parent.cget("bg")
        super().__init__(parent, bg=back)
        under, self.size = tk.Label(self, bg=back, bd=0), None
        under.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=fill)
        self.body.pack(fill="both", expand=True, padx=pad[0], pady=pad[1])

        def paint(e):
            if (e.width, e.height) != self.size:
                self.size = e.width, e.height
                self.pic = ImageTk.PhotoImage(rounded(e.width, e.height, 12, fill, back), master=self)
                under.config(image=self.pic)
        self.bind("<Configure>", paint)


class Stat(Card):
    """A big number with what it is underneath."""

    def __init__(self, parent, text, ink=INK):
        super().__init__(parent, (16, 10))
        self.number = tk.Label(self.body, text="0", bg=CARD, fg=ink, font=system.ui("semi", 19), anchor="w", bd=0)
        self.number.pack(fill="x")
        tk.Label(self.body, text=text, bg=CARD, fg=SOFT, font=system.ui("text", 9), anchor="w", bd=0).pack(fill="x")

    def set(self, value):
        self.number.config(text=value)


def stats(parent, *each):
    """A row of them, all the same width."""
    row, made = tk.Frame(parent, bg=parent.cget("bg")), []
    for i, (text, ink) in enumerate(each):
        s = Stat(row, text, ink)
        row.columnconfigure(i, weight=1, uniform="stat")
        s.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == len(each) - 1 else 6))
        made.append(s)
    return row, made


class Switch(tk.Label):
    """On or off."""

    def __init__(self, parent, on, flip):
        back = parent.cget("bg")
        self.pics = {v: ImageTk.PhotoImage(self._draw(v, back), master=parent) for v in (False, True)}
        super().__init__(parent, image=self.pics[bool(on())], bg=back, bd=0, cursor="hand2")
        self.bind("<Button-1>", lambda e: (flip(), self.config(image=self.pics[bool(on())])))

    @staticmethod
    def _draw(on, back):
        im = Image.new("RGB", (42 * 4, 24 * 4), back)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, 167, 95), 48, fill=HOT if on else "#3a3f50")
        x = 84 if on else 12
        d.ellipse((x, 12, x + 71, 83), fill="white" if on else "#aeb5c6")
        return im.resize((42, 24), Image.LANCZOS)


class Book(tk.Frame):
    """Pages, with a menu of them down the side."""
    WIDE, TALL = 176, 40

    def __init__(self, parent, title, under, badge, changed):
        super().__init__(parent, bg=PAGE)
        self.menu = tk.Frame(self, bg=SIDE, width=self.WIDE + 24)
        self.menu.pack(side="left", fill="y")
        self.menu.pack_propagate(False)
        self.area = tk.Frame(self, bg=PAGE)
        self.area.pack(side="left", fill="both", expand=True)
        top = tk.Frame(self.menu, bg=SIDE)
        top.pack(fill="x", padx=16, pady=(20, 18))
        small = badge.resize((34, 34), Image.LANCZOS)
        self.badge = ImageTk.PhotoImage(small, master=self)
        tk.Label(top, image=self.badge, bg=SIDE, bd=0).pack(side="left")
        words = tk.Frame(top, bg=SIDE)
        words.pack(side="left", padx=(10, 0))
        tk.Label(words, text=title, bg=SIDE, fg=INK, font=system.ui("semi", 11), bd=0, anchor="w").pack(fill="x")
        tk.Label(words, text=under, bg=SIDE, fg=SOFT, font=system.ui("text", 8), bd=0, anchor="w").pack(fill="x")
        self.items, self.now, self.changed = {}, None, changed

    def add(self, name, sign):
        """A new page. Returns its frame."""
        page = tk.Frame(self.area, bg=PAGE)
        cv = tk.Canvas(self.menu, width=self.WIDE, height=self.TALL, bg=SIDE, bd=0, highlightthickness=0, cursor="hand2")
        cv.pack(padx=12, pady=2)
        pics = {}
        for state, fill, ink in (("", SIDE, SOFT), ("over", "#1d202b", INK), ("on", HOT_SOFT, "#cfc4ff")):
            im = rounded(self.WIDE, self.TALL, 10, fill, SIDE)
            mark = Image.new("RGB", (96, 96), fill)
            glyph(ImageDraw.Draw(mark), (48, 48), sign, 64, ink, fill)
            im.paste(mark.resize((24, 24), Image.LANCZOS), (12, (self.TALL - 24) // 2))
            pics[state] = ImageTk.PhotoImage(im, master=self), INK if state else SOFT
        back = cv.create_image(0, 0, anchor="nw")
        text = cv.create_text(48, self.TALL // 2, text=name, anchor="w", font=system.ui("semi", 10))

        def paint(state):
            cv.itemconfig(back, image=pics[state][0])
            cv.itemconfig(text, fill=pics[state][1])
        paint("")
        cv.bind("<Enter>", lambda e: paint("on" if self.now is page else "over"))
        cv.bind("<Leave>", lambda e: paint("on" if self.now is page else ""))
        cv.bind("<Button-1>", lambda e: self.select(page))
        self.items[page] = paint
        return page

    def select(self, page):
        if page is self.now:
            return
        if self.now:
            self.now.pack_forget()
            self.items[self.now]("")
        self.now = page
        page.pack(fill="both", expand=True, padx=24, pady=(20, 20))
        self.items[page]("on")
        self.changed()

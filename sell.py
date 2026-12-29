"""A pretend ticket machine, for roleplay: sell a passenger a ticket when theirs is no good.

It's only for show. It never touches the game, and nobody pays or earns anything.
"""
import time
import tkinter as tk
from datetime import datetime

from PIL import Image, ImageDraw

import system
from panel import CLEAR, font, glyph, shade, wrap
from stations import stations

W, H = 320, 580
STEEL, DARK, NAVY, SCREEN = (196, 201, 208), (30, 33, 40), (18, 32, 74), (24, 50, 122)
TILE, YELLOW, GREEN, WHITE, MIST = (48, 82, 170), (255, 205, 0), (24, 148, 78), (255, 255, 255), (186, 202, 240)
ORANGE, PAPER, INK = (242, 106, 18), (246, 239, 218), (35, 26, 18)
SLOT, PRINT = (30, 446, 290, 566), 1.6              # where the ticket drops, and how long it takes
SHORT = {"Anytime": 1.0, "Off-Peak": .7, "Super Off-Peak": .55}


def fare(stops, kind, back, first, card):
    """A made-up price in pounds, dearer the further you go."""
    p = (2.6 + 1.9 * max(1, stops)) * SHORT.get(kind, 1) * (1.8 if back else 1) * (1.6 if first else 1) * (2 / 3 if card else 1)
    return round(p * 10) / 10


class Sale:
    """What's been picked on the machine."""

    def __init__(self, ticket, stops, here=None, today=None):
        """ticket: the passenger's own ticket, as kept in the Tickets tab. here: the stop we're at."""
        t = ticket or {}
        self.stops = list(dict.fromkeys(stops))
        if len(self.stops) < 2:                         # no timetable to go by
            self.stops = sorted(set(stations.codes.values()) | {n for n in (t.get("from"), t.get("to")) if stations.name(n or "")}) or ["Here", "There"]
        self.none = not t.get("kind")                   # they had no ticket at all
        last = len(self.stops) - 1
        at = lambda n: self.stops.index(n) if n in self.stops else None
        start = next((i for i in (at(t.get("from")), at(here)) if i is not None and i < last), 0)
        end = at(t.get("to"))
        self.a, self.b = start, end if end is not None and end > start else last
        kinds = [k for k in SHORT if any(k.lower() == a.lower() for a in t.get("allowed", []))]
        self.kinds = kinds or ["Anytime"]
        self.kind, self.back = self.kinds[-1], False
        self.must = bool(t.get("first_area"))           # only First Class is any good here
        self.first = self.must or bool(t.get("first"))
        day = today or datetime.now().date().isoformat()
        self.today = t.get("today") or day
        self.card = bool(t.get("card") and (t.get("card_until") or "") >= self.today)

    def step(self, end, way):
        """Move to the next stop. You can't travel backwards or nowhere."""
        if end == "a":
            self.a = min(max(0, self.a + way), len(self.stops) - 2)
            self.b = max(self.b, self.a + 1)
        else:
            self.b = min(max(1, self.b + way), len(self.stops) - 1)
            self.a = min(self.a, self.b - 1)

    @property
    def price(self):
        return fare(self.b - self.a, self.kind, self.back, self.first, self.card)

    @property
    def name(self):
        return f"{self.kind}{' Day' if self.kind == 'Anytime' else ''} {'Return' if self.back else 'Single'}"


def fit(text, face, size, width):
    while size > 9 and font(face, size).getlength(text) > width:
        size -= .5
    return font(face, size)


def printed(sale, k=1.0):
    """The ticket it prints. It says what it is, so nobody takes it for a real one."""
    z, w, h = 2 * k, 244, 112
    im = Image.new("RGB", (round(w * z), round(h * z)), PAPER)
    d = ImageDraw.Draw(im)
    s = lambda *v: tuple(n * z for n in v)
    for y in range(24, 92, 5):
        d.line(s(0, y, w, y), fill=(234, 224, 194), width=max(1, round(z / 2)))
    d.rectangle(s(0, 0, w, 21), fill=ORANGE)
    d.rectangle(s(0, 92, w, h), fill=ORANGE)

    def text(x, y, say, face, size, at="lm", ink=INK, most=230):
        d.text(s(x, y), say, font=fit(say, face, size * z, most * z), fill=ink, anchor=at)
    day = datetime.fromisoformat(sale.today)
    text(9, 11, sale.name, "bold", 12.5, most=150)
    text(w - 9, 11, "1st Class" if sale.first else "Standard", "semi", 11, "rm")
    text(9, 34, "From", "text", 10.5); text(42, 34, sale.stops[sale.a], "semi", 12.5, most=190)
    text(9, 51, "To", "text", 10.5); text(42, 51, sale.stops[sale.b], "semi", 12.5, most=190)
    text(9, 69, "Date", "text", 10.5); text(42, 69, f"{day:%d %b %Y}".upper(), "semi", 12)
    text(w - 9, 69, f"\u00a3{sale.price:.2f}", "bold", 14, "rm")
    text(9, 84, "With Fourthcard" if sale.card else "Any permitted route", "text", 9.5)
    text(w / 2, 102, "ROLEPLAY ONLY - NOT A GAME TICKET", "bold", 10.5, "mm")
    return im.resize((round(w * k), round(h * k)), Image.LANCZOS)


def draw(sale, page, k=1.0, out=0.0, clock="", sold=0, paper=None, hover=None):
    """(the machine as a picture, {button: (l, t, r, b)}). out: how far the ticket has come out, 0 to 1."""
    z = 2 * k
    im = Image.new("RGB", (round(W * z), round(H * z)), STEEL)
    d, hot = ImageDraw.Draw(im), {}
    s = lambda *v: tuple(n * z for n in v)

    def text(x, y, say, face, size, ink=WHITE, at="lm", most=260):
        d.text(s(x, y), say, font=fit(say, face, size * z, most * z), fill=ink, anchor=at)

    def button(name, l, t, r, b, say, back=TILE, ink=WHITE, size=12.5, face="semi"):
        if hover == name:
            back = shade(back, WHITE, .16)
        d.rounded_rectangle(s(l, t + 2, r, b + 2), 5 * z, fill=shade(back, (0, 0, 0), .45))      # stands out like a real key
        d.rounded_rectangle(s(l, t, r, b), 5 * z, fill=back)
        text((l + r) / 2, (t + b) / 2, say, face, size, ink, "mm", r - l - 8)
        hot[name] = tuple(round(v * k) for v in (l, t, r, b))
    for y in range(0, H, 3):                            # brushed steel
        d.line(s(0, y, W, y), fill=shade(STEEL, WHITE if y % 2 else DARK, .10 if y % 2 else .035), width=round(z))
    # the sign on top
    d.rectangle(s(0, 0, W, 46), fill=NAVY)
    d.rectangle(s(0, 46, W, 50), fill=YELLOW)
    glyph(d, s(27, 23), "\ue7c0", 23 * z, YELLOW, NAVY)
    text(48, 23, "Ticket machine", "bold", 20)
    glyph(d, s(W - 22, 23), "\ue711", 13 * z, WHITE if hover == "close" else MIST, NAVY)
    hot["close"] = tuple(round(v * k) for v in (W - 40, 6, W - 4, 42))
    # the screen
    d.rounded_rectangle(s(12, 58, W - 12, 364), 9 * z, fill=(12, 13, 17))
    d.rectangle(s(20, 66, W - 20, 356), fill=SCREEN)
    d.rectangle(s(20, 66, W - 20, 92), fill=shade(SCREEN, (0, 0, 0), .4))
    top = {"pick": "Choose a ticket", "pay": "How are they paying?", "wait": "Please wait", "print": "Printing", "done": "Ticket sold"}[page]
    text(30, 79, top, "semi", 14)
    text(W - 30, 79, clock, "text", 13, MIST, "rm")
    pounds = f"\u00a3{sale.price:.2f}"
    if page == "pick":
        for name, label, y, i in (("a", "From", 98, sale.a), ("b", "To", 134, sale.b)):
            d.rectangle(s(26, y, W - 26, y + 32), fill=shade(SCREEN, (0, 0, 0), .22))
            text(34, y + 16, label, "text", 11.5, MIST)
            text(66, y + 16, sale.stops[i], "semi", 14, most=150)
            button(name + "-", W - 92, y + 3, W - 62, y + 27, "\u2039", size=18)
            button(name + "+", W - 58, y + 3, W - 28, y + 27, "\u203a", size=18)
        wide = (W - 52 - 6 * (len(sale.kinds) - 1)) / len(sale.kinds)
        for i, kind in enumerate(sale.kinds):
            l, on = 26 + i * (wide + 6), kind == sale.kind
            button("kind " + kind, l, 174, l + wide, 208, kind, YELLOW if on else TILE, NAVY if on else WHITE)
        for name, l, r, say, on in (("single", 26, 91, "Single", not sale.back), ("return", 95, 158, "Return", sale.back),
                                    ("standard", 166, 231, "Standard", not sale.first), ("first", 235, 294, "1st", sale.first)):
            if name == "standard" and sale.must:
                continue
            button(name, l, 218, r, 244, say, YELLOW if on else TILE, NAVY if on else WHITE, 12)
        button("card", 26, 254, W - 26, 280, "Fourthcard: a third off" if sale.card else "No Fourthcard", YELLOW if sale.card else TILE, NAVY if sale.card else WHITE, 12)
        text(28, 313, pounds, "bold", 27, YELLOW)
        text(28, 336, "Pretend price", "text", 11, MIST)
        button("buy", 136, 294, W - 26, 344, "Sell ticket", GREEN, size=17, face="bold")
    elif page == "pay":
        text(W / 2, 122, pounds, "bold", 34, YELLOW, "mm")
        text(W / 2, 150, f"{sale.name}, {'1st Class' if sale.first else 'Standard'}", "text", 12.5, WHITE, "mm")
        button("paid card", 28, 172, 156, 248, "Card", size=18, face="bold")
        button("paid cash", 164, 172, W - 28, 248, "Cash", size=18, face="bold")
        text(W / 2, 272, "It's all pretend. No Robux, points or", "text", 12, MIST, "mm")
        text(W / 2, 288, "money change hands.", "text", 12, MIST, "mm")
        button("back", 28, 308, W - 28, 342, "Back")
    elif page in ("wait", "print"):
        text(W / 2, 170, "Payment accepted" if page == "print" else "Checking payment...", "semi", 18, WHITE, "mm")
        text(W / 2, 200, "Your ticket is printing below" if page == "print" else pounds, "text", 13, MIST, "mm")
        d.rounded_rectangle(s(60, 228, W - 60, 238), 5 * z, fill=shade(SCREEN, (0, 0, 0), .4))
        if out > .02:
            d.rounded_rectangle(s(60, 228, 60 + (W - 120) * out, 238), 5 * z, fill=YELLOW)
    else:
        d.ellipse(s(W / 2 - 21, 102, W / 2 + 21, 144), fill=GREEN)
        glyph(d, s(W / 2, 123), "\ue73e", 21 * z, WHITE, GREEN)
        y = 164
        for line, face, ink in ([(l, "semi", WHITE) for l in wrap("Now kick them off in the game." if sale.none else "Now reject their old ticket.", font("semi", 14 * z), 250 * z)]
                                + [(l, "text", MIST) for l in wrap("The game doesn't know about this one, so nothing changes there.", font("text", 12.5 * z), 250 * z)]):
            text(W / 2, y, line, face, 14 if face == "semi" else 12.5, ink, "mm")
            y += 19
        text(W / 2, 274, f"Pretend tickets sold: {sold}", "text", 12, MIST, "mm")
        button("again", 28, 300, 156, 342, "Sell another")
        button("close done", 164, 300, W - 28, 342, "Finish", GREEN)
    # the notice, always there
    d.rectangle(s(0, 372, W, 396), fill=YELLOW)
    text(W / 2, 384, "ROLEPLAY ONLY: YOU DON'T EARN ANYTHING", "bold", 12.5, NAVY, "mm", 304)
    # card reader and coin slot
    d.rounded_rectangle(s(20, 404, 190, 436), 5 * z, fill=DARK)
    for i in range(4):                                  # contactless lights
        lit = page in ("print", "done") or page == "wait" and i < 2
        d.ellipse(s(30 + i * 13, 416, 38 + i * 13, 424), fill=(70, 220, 120) if lit else (70, 76, 90))
    text(90, 420, "Tap or insert card", "text", 11, (200, 206, 218), most=94)
    d.rounded_rectangle(s(204, 404, 300, 436), 5 * z, fill=shade(STEEL, DARK, .18))
    d.rounded_rectangle(s(284, 409, 288, 431), 2 * z, fill=(15, 16, 20))
    text(214, 420, "Coins", "semi", 11.5, DARK)
    # the tray
    l, t, r, b = SLOT
    d.rounded_rectangle(s(l - 10, t - 4, r + 10, b + 6), 8 * z, fill=shade(STEEL, DARK, .45))
    d.rounded_rectangle(s(l - 4, t, r + 4, b), 5 * z, fill=(16, 17, 21))
    if not out:
        text((l + r) / 2, (t + b) / 2, "Tickets", "semi", 13, (88, 94, 108), "mm")
    d.rectangle(s(0, 0, W - .5, H - .5), outline=shade(STEEL, DARK, .6), width=round(z))
    im = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
    if out and paper:
        room = im.crop(tuple(round(v * k) for v in (l, t + 3, r, b - 1)))
        room.paste(paper, ((room.width - paper.width) // 2, round((paper.height + 3 * k) * out) - paper.height))
        im.paste(room, (round(l * k), round((t + 3) * k)))
    return im, hot


class Machine:
    """The machine's window. Never takes focus, so the game keeps the keyboard."""

    def __init__(self, root, cover):
        """cover: told where it is on the screen (or None), so the ticket reader ignores it."""
        self.root, self.cover, self.win = root, cover, None
        self.sold, self.sale, self.page, self.hot, self.hover = 0, None, "pick", {}, None

    @property
    def open(self):
        return self.win is not None

    def show(self, ticket, stops, here, game, low=60):
        """game: the game window, in Tk's units. low: how far down it starts, to miss what's at the top."""
        self.close()
        self.args = ticket, list(stops), here
        self.sale, self.page = Sale(*self.args), "pick"
        x0, y0, x1, y1 = game
        n = system.scale()
        self.k = max(.6, (y1 - y0) / 1080)
        w = self.win = tk.Toplevel(self.root, bg="#%02x%02x%02x" % STEEL)
        w.overrideredirect(True)
        w.geometry("10x10+-9000+-9000")
        self.face = tk.Label(w, bd=0, highlightthickness=0, bg="#%02x%02x%02x" % STEEL)
        self.face.pack(fill="both", expand=True)
        self.h = system.float_window(w)
        self.size = round(W * self.k), round(H * self.k)
        self.at = [x1 - self.size[0] - round(8 * self.k), y0 + round(low * self.k)]
        for ev, do in (("<Button-1>", self._down), ("<B1-Motion>", self._drag), ("<ButtonRelease-1>", self._up), ("<Motion>", self._move)):
            self.face.bind(ev, do)
        self.grip = self.pressed = self.shown = None
        self.z = self.k * n
        self._place()
        self._tick()

    def close(self):
        if self.win:
            self.win.destroy()
            self.win = None
            self.cover(None)

    def _place(self):
        x, y, n = *self.at, system.scale()
        system.place(self.h, x, y, *self.size)
        self.cover((round(x * n), round(y * n), round((x + self.size[0]) * n), round((y + self.size[1]) * n)))

    def _under(self, e):
        n = system.scale()
        x, y = e.x * n, e.y * n
        return next((name for name, (l, t, r, b) in self.hot.items() if l <= x <= r and t <= y <= b), None)

    def _down(self, e):
        self.pressed = self._under(e)
        self.grip = None if self.pressed else (e.x_root - self.at[0], e.y_root - self.at[1])

    def _drag(self, e):
        if self.grip:
            self.at = [e.x_root - self.grip[0], e.y_root - self.grip[1]]
            self._place()

    def _up(self, e):
        name, self.grip = self.pressed, None
        self.pressed = None
        if name and name == self._under(e):
            self.press(name)

    def _move(self, e):
        self.hover = self._under(e)
        self.face.config(cursor="hand2" if self.hover else "fleur")

    def press(self, name):
        s = self.sale
        if name in ("close", "close done"):
            self.close()
            return
        if name in ("a-", "a+", "b-", "b+"):
            s.step(name[0], 1 if name[1] == "+" else -1)
        elif name.startswith("kind "):
            s.kind = name[5:]
        elif name in ("single", "return"):
            s.back = name == "return"
        elif name in ("standard", "first"):
            s.first = name == "first" or s.must
        elif name == "card":
            s.card = not s.card
        elif name == "buy":
            self.page = "pay"
        elif name == "back":
            self.page = "pick"
        elif name.startswith("paid"):
            self.page, self.since = "wait", time.monotonic()
        elif name == "again":
            self.sale, self.page = Sale(*self.args), "pick"

    def _tick(self):
        if not self.win:
            return
        out = 1.0 if self.page == "done" else 0.0
        if self.page in ("wait", "print"):
            age = time.monotonic() - self.since
            if self.page == "wait" and age > .9:
                self.page, self.since, age = "print", time.monotonic(), 0
                self.paper = printed(self.sale, self.z)
            if self.page == "print":
                out = min(1.0, max(.01, round(age / PRINT * 24) / 24))      # in little jerks, like a real one
                if age > PRINT + .3:
                    self.page, self.sold, out = "done", self.sold + 1, 1.0
        s = self.sale
        now = self.page, out, self.hover, f"{datetime.now():%H:%M}", s.a, s.b, s.kind, s.back, s.first, s.card
        if now != self.shown:
            self.shown = now
            pic, self.hot = draw(s, self.page, self.z, out, now[3], self.sold, getattr(self, "paper", None), self.hover)
            system.show(self.face, self.h, pic, CLEAR)
        self.win.after(30, self._tick)

"""Shows where it's looking, over the game, and lets you put it right by drawing a box round the real thing.

Nothing is ever drawn inside a box it reads from, so the reader never sees our own writing."""
import time
import tkinter as tk

import checker as c
import driver
import keys
import lens
import system
import trip

GOOD, SOSO, BAD = "#7fe0a3", "#ffc861", "#ff8a8f"
CARD, INK, SOFT, HOT, GREY = "#1e212b", "#f4f6fa", "#a9b0c0", "#8a5cff", "#343948"
#        name on the button, what to draw round
PARTS = {"timetable": ("Timetable", "the whole timetable, right to its edges"),
         "ticket": ("Ticket", "the whole ticket"),
         "types": ("Valid types", "the whole box of valid ticket types, right to its edges"),
         "buttons": ("Buttons", "Cancel and Accept Ticket together, as one box"),
         "message": ("Message", "the message box at the top, like \"Doors open\""),
         "points": ("Points", "the dark shape with your points in it"),
         "driver": ("Driver", "the box with the next station in it, right to its edges")}


def verdict(table):
    """(how the timetable's going in plain words, colour)"""
    now, seen = table.now, table.now.seen
    if table.find:
        return "Looking for it...", SOSO
    if time.monotonic() - table.missed < 5:
        return "Couldn't find it. Open the timetable in the game, or press Draw it.", BAD
    if not seen or not seen["head"]:
        return "Can't see the timetable in this box. Press Find it, or Draw it.", BAD
    if not seen["rows"]:
        return "Found it, but can't read any stops. Check the box fits it, and that it's open.", BAD
    n = len(now.rows)
    lost = len(seen["missed"]) + sum(1 for r in seen["rows"] if not r[2])
    if lost:
        return f"Reading {n} stops, but not {lost} of them. Check the box fits.", SOSO
    if now.complete:
        return f"Working: it has read all {n} stops.", GOOD
    return f"Working: {n} stops so far. Scroll it from top to bottom once.", GOOD


def label(row):
    """(what to write beside a row, colour)"""
    _, t, name = row
    return (f"{t // 60:02d}:{t % 60:02d}  {name}", GOOD) if name else (f"{t // 60:02d}:{t % 60:02d}  can't read the name", SOSO)


def check(part, grab, box):
    """Read one part right now: (what it says in plain words, colour, boxes to show in the window)."""
    W, H = box[2] - box[0], box[3] - box[1]
    k, whole = H / 1080, lambda rect: [lens.back(part, W, H, rect)]
    if part == "ticket":
        img = lens.whole(grab, box)
        cards = c.find_cards(img)
        t = c.read_ticket(img, cards)
        at = [lens.back(part, W, H, b) for b in cards]
        if t is None:
            return (("Can see a card, but can't read a ticket on it. Press Draw it." if cards else
                     "Can't see a ticket. Open one in the game, then press Draw it if this doesn't change."), BAD, at)
        said = f"{t.kind or '?'}, {t.origin or '?'} to {t.dest or '?'}, {t.day.strftime('%d %b %Y') if t.day else 'no date'}"
        return "Read: " + said, GOOD if t.kind and t.origin and t.dest and t.day else SOSO, at
    if part == "types":
        r = c.read_rules(lens.frame(grab, box, "types"))
        at = whole((W - 143 * k, H - 300 * k, W - 7 * k, H - 7 * k))
        if not (r.allowed or r.blocked):
            return "Can't see the ticket types. They only show on a train. If they're there, press Draw it.", BAD, at
        said = f"valid: {', '.join(r.allowed) or 'none'}. Not valid: {', '.join(r.blocked) or 'none'}."
        return (f"Read: {r.today:%d/%m/%Y}, " if r.today else "Can't read the date, but ") + said, GOOD if r.today else SOSO, at
    if part == "buttons":
        rect = keys.where(W, H)
        words = [(l[2], l[3]) for scale in (2, 3) for l in c.ocr(lens.see(grab, box, part, rect), scale=scale)]
        go, stay = keys.target(words, keys.E), keys.target(words, keys.Q)
        lit = c.is_prompt(lens.see(grab, box, part, c.prompt_box(W, H)))
        if not go and not stay:
            return "Can't see the buttons. Open a ticket first, then press Draw it if this doesn't change.", BAD, whole(rect)
        if not (go and stay and lit):
            return "Only sees some of the buttons. Press Draw it.", SOSO, whole(rect)
        return f"Read: Cancel and {go[0]}.", GOOD, whole(rect)
    if part == "message":
        rect = trip.Watch.places(grab, box)[0]
        text = trip.Watch.read(lens.see(grab, box, part, rect))
        return ((f"Read: {text}", GOOD) if text else
                ("Nothing there now. It only shows at stations, so try again when it does.", SOSO)) + (whole(rect),)
    if part == "driver":
        got, at = driver.look(grab, box), whole(lens.usual(part, W, H))
        if not got:
            return "Can't see what's next. It only shows while you're driving. If it's there, press Draw it.", BAD, at
        far = "at the platform" if got["here"] else f"{got['miles']:.2f} miles" if got["miles"] is not None else "can't read how far"
        return f"Read: {got['name']}, {got['due']}, {far}.", GOOD if got["miles"] is not None else SOSO, at
    rect = trip.Watch.score_at(W, H)
    n = trip.points(lens.see(grab, box, part, rect))
    return ((f"Read: {n:,} points.", GOOD) if n is not None else ("Can't read your points here. Press Draw it.", BAD)) + (whole(rect),)


KEPT = "Got it. It'll use that from now on.", GOOD
FINE = "It already reads that properly without your box, so it's gone back to normal.", GOOD
LOST = "Couldn't read it in that box, so nothing has changed. Is it open, and all inside your box?", BAD


def right_size(cards, H):
    """True if one of these is exactly as big as a ticket should be."""
    k = H / 1080
    return any(286 < (r - l) / k < 312 and (355 < (b - t) / k < 395 or 155 < (b - t) / k < 190) for l, t, r, b in cards)


def works(part, grab, box, areas):
    """Whether a part reads properly with these boxes in use."""
    W, H = box[2] - box[0], box[3] - box[1]
    lens.trying(areas)
    try:
        if part == "ticket":
            cards = c.find_cards(lens.whole(grab, box))
            if cards and not right_size(cards, H):
                return False
        return check(part, grab, box)[1] == GOOD
    finally:
        lens.trying(None)


def tickets_in(rect, grab, box, others):
    """Ticket sizes to try, from the cards found inside a drawn box, however loosely it was drawn."""
    W, H = box[2] - box[0], box[3] - box[1]
    seen = []
    for size in (1, .8, 1.25, .64, 1.55, 1.9):
        w = 299 * H / 1080 * size
        lens.trying({**others, "ticket": [-w / 2 / H, 0, w / H, w / H]})
        try:
            cards = [lens.back("ticket", W, H, b) for b in c.find_cards(lens.see(grab, box, "ticket", (0, 0, W, H)))]
        finally:
            lens.trying(None)
        for l, t, r, b in cards:
            x, y = (l + r) / 2, (t + b) / 2
            if rect[0] < x < rect[2] and rect[1] < y < rect[3] and not any(abs(r - l - v) < 4 for v in seen):
                seen.append(r - l)
                yield [round(-(r - l) / 2 / H, 5), 0, round((r - l) / H, 5), round((b - t) / H, 5)]


def settle(part, rect, grab, box, settings):
    """Work out what a drawn box means and keep it, but only if it reads properly. Returns what to say.
    rect is inside the window."""
    W, H = box[2] - box[0], box[3] - box[1]
    if part == "timetable":
        l, t, r, b = rect
        w = r - l
        x, y, x2, y2 = (max(0, int(l - w * .15)), max(0, int(t - w * .15)), min(W, int(r + w * .15)), min(H, int(b + w * .1)))
        near = c._find(grab((box[0] + x, box[1] + y, box[0] + x2, box[1] + y2)), 2, x, y, H)
        best = 0, None
        for place in ([], near and near[0] and c.table_place(H, near[1]), c.table_place(H, (l, r, b))):
            if place or place == []:
                area, s = c.table_area(W, H, place), c.Schedule()
                s.update(lens.frame(grab, box, "schedule", area=area), area)
                n = sum(1 for row in s.seen["rows"] if row[2]) - len(s.seen["missed"])
                if n > best[0]:
                    best = n, place
        if best[1] is None:
            return LOST
        settings.set("table", best[1])
        return KEPT if best[1] else FINE
    others = {p: v for p, v in lens.areas.items() if p != part}
    if works(part, grab, box, others):
        use(settings, others)
        return FINE
    for at in tickets_in(rect, grab, box, others) if part == "ticket" else [lens.keep(part, W, H, rect)]:
        new = {**others, part: at}
        if lens.sane(new) == new and works(part, grab, box, new):
            use(settings, new)
            return KEPT
    return LOST


def use(settings, new):
    settings.set("areas", new)
    lens.areas = new


def moved(area, dx, dy):
    l, r, b = area
    return l + dx, r + dx, b + dy


def sized(area, dx):
    l, r, b = area
    return l, max(l + 90, min(r + dx, l + 900)), b


class Debug:
    """The boxes, a bar of buttons, a corner to resize the timetable's box by, and a sheet to draw on."""
    EDGE, WIDE, TALL, GRIP = 5, 600, 116, 26

    def __init__(self, root, settings, table, clear):
        self.root, self.settings, self.table, self.clear = root, settings, table, clear
        self.on, self.wins, self.last, self.box = False, None, None, None
        self.area = self.held = None                    # while the timetable's box is being dragged
        self.part, self.look, self.looked = "timetable", None, 0.0      # what's being checked, and how it went
        self.news = None                                # how the last box you drew went, for a few seconds
        self.drawing, self.start, self.done = False, None, None         # done: (part, box) waiting to be kept
        table.extra = self.work

    def _make(self):
        def window(through, bg=CARD):
            w = tk.Toplevel(self.root, bg=self.clear if through else bg)
            w.overrideredirect(True)
            w.geometry("10x10+-9000+-9000")
            if not through:
                w.pack_propagate(False)
            return w
        art, bar, corner, sheet = window(True), window(False), window(False), window(False, "black")
        self.art = tk.Canvas(art, bg=self.clear, highlightthickness=0)
        self.art.pack(fill="both", expand=True)

        def button(parent, text, do, hot=False):
            b = tk.Label(parent, text=text, bg=HOT if hot else GREY, fg="white", font=system.ui("semi", 9),
                         padx=9, pady=3, cursor="hand2")
            b.bind("<Button-1>", lambda e: (do(), system.back_to_game()))
            return b
        top = tk.Frame(bar, bg=CARD)
        top.pack(fill="x", padx=10, pady=(8, 2))
        self.title = tk.Label(top, bg=CARD, fg=INK, font=system.ui("semi", 10))
        self.title.pack(side="left")
        button(top, "Done", lambda: self.show(False)).pack(side="right", padx=(5, 0))
        button(top, "Put back", self.put_back).pack(side="right", padx=(5, 0))
        button(top, "Draw it", self.draw, True).pack(side="right", padx=(5, 0))
        self.finds = button(top, "Find it", self.find, True)
        row = tk.Frame(bar, bg=CARD)
        row.pack(fill="x", padx=10, pady=(4, 2))
        self.tabs = {}
        for part, (name, _) in PARTS.items():
            self.tabs[part] = button(row, name, lambda part=part: self.pick(part))
            self.tabs[part].pack(side="left", padx=(0, 5))
        self.said = tk.Label(bar, bg=CARD, fg=SOFT, font=system.ui("text", 9), anchor="nw", justify="left",
                             wraplength=self.WIDE - 24)
        self.said.pack(fill="both", expand=True, padx=10, pady=(2, 6))
        grip = tk.Label(corner, text="\u2922", bg=HOT, fg="white", font=system.ui("semi", 12), cursor="sizing")
        grip.pack(fill="both", expand=True)
        for w, how in ((bar, "move"), (top, "move"), (self.title, "move"), (self.said, "move"), (grip, "size")):
            w.bind("<Button-1>", lambda e, how=how: self._press(e, how))
            w.bind("<B1-Motion>", self._drag)
            w.bind("<ButtonRelease-1>", self._drop)
        self.sheet = tk.Canvas(sheet, bg="black", highlightthickness=0, cursor="crosshair")
        self.sheet.pack(fill="both", expand=True)
        self.sheet.bind("<Button-1>", self._begin)
        self.sheet.bind("<B1-Motion>", self._stretch)
        self.sheet.bind("<ButtonRelease-1>", self._end)
        for right in ("<Button-2>", "<Button-3>"):          # which one it is depends on the computer
            self.sheet.bind(right, lambda e: self._stop())
        self.wins = {"art": system.float_window(art, through=True, clear=self.clear, alpha=.9),
                     "bar": system.float_window(bar), "corner": system.float_window(corner),
                     "sheet": system.float_window(sheet, alpha=.45)}
        self._hide()
        self.pick(self.part)

    def show(self, on=True):
        self.on, self.last = on, None
        if on and not self.wins:
            self._make()
        if not on and self.wins:
            self._hide()

    def _away(self, *names):
        for n in names:
            system.place(self.wins[n], -9000, -9000, 10, 10)

    def _hide(self):
        self.area = self.held = self.start = None
        self.drawing = False
        self._away(*self.wins)

    def pick(self, part):
        """Choose what to check."""
        self.part, self.look, self.looked, self.last, self.news = part, None, 0.0, None, None
        for p, b in self.tabs.items():
            b.config(bg=HOT if p == part else GREY)
        first = part == "timetable"
        self.title.config(text="Drag me to move the box" if first else f"Checking: {PARTS[part][0]}")
        self.finds.pack(side="right", padx=(5, 0)) if first else self.finds.pack_forget()
        if not first:
            self._away("corner")

    # ----- on the reading thread -----
    def work(self, grab, box):
        done = self.done
        if done:
            time.sleep(.3)                              # let the sheet clear first
            try:
                self.news = (*settle(*done, grab, box, self.settings), time.monotonic() + 6)
            finally:
                self.done, self.looked = None, 0.0
            self.table.version += 1
            if done[0] == "timetable":
                self.table.reset.set()
        part = self.part
        if self.on and not self.drawing and part != "timetable" and time.monotonic() - self.looked > 1:
            look = check(part, grab, box)
            self.looked = time.monotonic()
            if part == self.part:
                self.look = look

    # ----- putting it right -----
    def find(self):
        self.table.find = True

    def put_back(self):
        if self.part == "timetable":
            self.settings.set("table", [])
            self.table.reset.set()
        else:
            use(self.settings, {p: v for p, v in lens.areas.items() if p != self.part})
            self.look, self.looked = None, 0.0

    def draw(self):
        if not self.box:
            return
        n = system.scale()
        x0, y0, x1, y1 = (v / n for v in self.box)
        self.drawing, self.start, self.last = True, None, None
        self._away("art", "bar", "corner")
        self.sheet.delete("all")
        self.sheet.create_text((x1 - x0) / 2, (y1 - y0) * .2, text=f"Draw a box round {PARTS[self.part][1]}", fill="white",
                               font=system.ui("semi", 18), tags="says")
        self.sheet.create_text((x1 - x0) / 2, (y1 - y0) * .2 + 34, text="Hold the left button and drag from one corner to the other. "
                               "Right-click to go back.", fill="white", font=system.ui("text", 12), tags="says")
        system.place(self.wins["sheet"], int(x0), int(y0), int(x1 - x0), int(y1 - y0))

    def _begin(self, e):
        self.start = e.x, e.y

    def _stretch(self, e):
        if self.start:
            self.sheet.delete("box")
            self.sheet.create_rectangle(*self.start, e.x, e.y, outline="white", width=3, tags="box")

    def _end(self, e):
        if not self.start:
            return
        n, (x, y) = system.scale(), self.start
        l, r = sorted((x * n, e.x * n))
        t, b = sorted((y * n, e.y * n))
        self.start = None
        if r - l < 20 or b - t < 10:                    # a click, not a box: let them try again
            self.sheet.delete("box")
            return
        self.look, self.done = None, (self.part, (l, t, r, b))
        self._stop()

    def _stop(self):
        self.drawing, self.start = False, None
        self._away("sheet")
        system.back_to_game()

    def _press(self, e, how):
        if self.box and self.part == "timetable":
            self.held = how, e.x_root, e.y_root, self._now()

    def _drag(self, e):
        if self.held:
            how, x, y, was = self.held
            n = system.scale()
            dx, dy = (e.x_root - x) * n, (e.y_root - y) * n
            self.area = moved(was, dx, dy) if how == "move" else sized(was, dx)

    def _drop(self, e):
        if self.area and self.box:
            self.settings.set("table", c.table_place(self.box[3] - self.box[1], self.area))
            self.table.reset.set()                      # what it read from the wrong place is no use
        self.area = self.held = None
        system.back_to_game()

    def _now(self):
        x0, y0, x1, y1 = self.box
        return self.area or c.table_area(x1 - x0, y1 - y0, self.settings["table"])

    # ----- drawing it -----
    def tick(self):
        if not self.on:
            return
        box = self.table.box
        if not box:                                     # the game's hidden
            if self.last or self.drawing:
                self.last = None
                self._hide()
            return
        self.box = box
        if self.drawing:
            return
        if self.part == "timetable":
            self._timetable(box)
        else:
            self._other(box)

    def _bar(self, box, x, y):
        """Kept on the game, wherever it's asked to go."""
        x0, y0, x1, y1 = box
        system.place(self.wins["bar"], int(max(x0, min(x, x1 - self.WIDE))), int(max(y0, min(y, y1 - self.TALL))), self.WIDE, self.TALL)

    def _news(self):
        news = self.news
        return news[:2] if news and not self.done and time.monotonic() < news[2] else None

    def _other(self, box):
        said, colour, rects = self.look or ("Looking...", SOSO, [])
        if self.done:
            said, colour, rects = "Looking in your box...", SOSO, []
        said, colour = self._news() or (said, colour)
        what = box, said, colour, rects
        if what == self.last:
            return
        self.last = what
        n, e = system.scale(), self.EDGE
        x0, y0, x1, y1 = (v / n for v in box)
        system.place(self.wins["art"], int(x0), int(y0), int(x1 - x0), int(y1 - y0))
        self.art.delete("all")
        for l, t, r, b in rects:
            self.art.create_rectangle(l / n - e, t / n - e, r / n + e, b / n + e, outline=colour, width=3)
        self.said.config(text=said, fg=colour)
        self._bar((x0, y0, x1, y1), x0 + 16, y0 + (y1 - y0) * .07)

    def _timetable(self, box):
        seen, area = self.table.now.seen, self._now()
        said, colour = ("Let go when it fits the timetable's left, right and bottom edges.", INK) if self.area else (
            "Looking in your box...", SOSO) if self.done else self._news() or verdict(self.table)
        rows = [] if self.area or self.done or self.table.find or not seen or not seen["head"] else (
            [(r[0], *label(r)) for r in seen["rows"]] + [(y, "can't read this row", BAD) for y in seen["missed"]])
        what = box, area, said, colour, rows
        if what == self.last:
            return
        self.last = what
        n, e = system.scale(), self.EDGE
        l, r, b = (v / n for v in area)
        x0, y0, x1, y1 = (v / n for v in box)
        k = (r - l) / 201
        l, r, b, t = l + x0, r + x0, b + y0, b + y0 - 325 * k
        W, H = r - l + 2 * e + 300, b - t + 2 * e
        system.place(self.wins["art"], int(l - e), int(t - e), int(W), int(H))
        cv = self.art
        cv.delete("all")
        cv.create_rectangle(1, 1, r - l + 2 * e - 2, H - 2, outline=HOT if self.area else colour, width=3)
        for y, text, ink in rows:
            y = y / n + y0 - t + e
            x = r - l + 2 * e
            cv.create_line(x, y, x + 14, y, fill=ink, width=2)
            i = cv.create_text(x + 22, y, text=text, fill=ink, font=system.ui("semi", 10), anchor="w")
            x2, y2, x3, y3 = cv.bbox(i)
            cv.tag_lower(cv.create_rectangle(x2 - 6, y2 - 1, x3 + 6, y3 + 1, fill=CARD, outline=""), i)
        self.said.config(text=said, fg=colour)
        self._bar((x0, y0, x1, y1), l - e, t - e - 6 - self.TALL)
        system.place(self.wins["corner"], int(r + e + 2), int(max(y0, t - e)), self.GRIP, self.GRIP)

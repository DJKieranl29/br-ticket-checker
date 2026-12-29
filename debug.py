"""Shows where it thinks the timetable is, over the game, and lets you move and resize it.

Nothing is ever drawn inside the box itself, so the reader never sees our own writing."""
import time
import tkinter as tk

import checker as c
import system

GOOD, SOSO, BAD = "#7fe0a3", "#ffc861", "#ff8a8f"
CARD, INK, SOFT, HOT, GREY = "#1e212b", "#f4f6fa", "#a9b0c0", "#8a5cff", "#343948"


def verdict(table):
    """(how it's going in plain words, colour)"""
    now, seen = table.now, table.now.seen
    if table.find:
        return "Looking for it...", SOSO
    if time.monotonic() - table.missed < 5:
        return "Couldn't find it. Open the timetable in the game, or drag this box over it.", BAD
    if not seen or not seen["head"]:
        return "Can't see the timetable in this box. Press Find it, or drag the box over it.", BAD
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


def moved(area, dx, dy):
    l, r, b = area
    return l + dx, r + dx, b + dy


def sized(area, dx):
    l, r, b = area
    return l, max(l + 90, min(r + dx, l + 900)), b


class Debug:
    """The box, a bar to drag it by, and a corner to resize it."""
    EDGE = 5

    def __init__(self, root, settings, table, clear):
        self.root, self.settings, self.table, self.clear = root, settings, table, clear
        self.on, self.wins, self.last, self.box = False, None, None, None
        self.area = self.held = None                    # while it's being dragged

    def _make(self):
        def window(through):
            w = tk.Toplevel(self.root, bg=self.clear if through else CARD)
            w.overrideredirect(True)
            w.geometry("10x10+-9000+-9000")
            if not through:
                w.pack_propagate(False)
            return w
        art, bar, corner = window(True), window(False), window(False)
        self.art = tk.Canvas(art, bg=self.clear, highlightthickness=0)
        self.art.pack(fill="both", expand=True)
        top = tk.Frame(bar, bg=CARD)
        top.pack(fill="x", padx=10, pady=(8, 2))
        title = tk.Label(top, text="Drag me to move the box", bg=CARD, fg=INK, font=system.ui("semi", 10), cursor="fleur")
        title.pack(side="left")
        for text, do in (("Done", lambda: self.show(False)), ("Put back", self.put_back), ("Find it", self.find)):
            b = tk.Label(top, text=text, bg=HOT if text == "Find it" else GREY, fg="white", font=system.ui("semi", 9),
                         padx=9, pady=3, cursor="hand2")
            b.bind("<Button-1>", lambda e, do=do: (do(), system.back_to_game()))
            b.pack(side="right", padx=(5, 0))
        self.said = tk.Label(bar, bg=CARD, fg=SOFT, font=system.ui("text", 9), anchor="nw", justify="left",
                             wraplength=self.WIDE - 24, cursor="fleur")
        self.said.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        grip = tk.Label(corner, text="\u2922", bg=HOT, fg="white", font=system.ui("semi", 12), cursor="sizing")
        grip.pack(fill="both", expand=True)
        for w, how in ((bar, "move"), (top, "move"), (title, "move"), (self.said, "move"), (grip, "size")):
            w.bind("<Button-1>", lambda e, how=how: self._press(e, how))
            w.bind("<B1-Motion>", self._drag)
            w.bind("<ButtonRelease-1>", self._drop)
        self.wins = {"art": system.float_window(art, through=True, clear=self.clear, alpha=.9),
                     "bar": system.float_window(bar), "corner": system.float_window(corner)}
        self._hide()

    WIDE, TALL, GRIP = 400, 78, 26

    def show(self, on=True):
        self.on, self.last = on, None
        if on and not self.wins:
            self._make()
        if not on and self.wins:
            self._hide()

    def _hide(self):
        self.area = self.held = None
        for h in self.wins.values():
            system.place(h, -9000, -9000, 10, 10)

    # ----- putting it right -----
    def find(self):
        self.table.find = True

    def put_back(self):
        self.settings.set("table", [])
        self.table.reset.set()

    def _press(self, e, how):
        if self.box:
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
        box, seen = self.table.box, self.table.now.seen
        if not box:                                     # the game's hidden
            if self.last:
                self.last = None
                self._hide()
            return
        self.box = box
        area = self._now()
        said, colour = ("Let go when it fits the timetable's left, right and bottom edges.", INK) if self.area else verdict(self.table)
        rows = [] if self.area or self.table.find or not seen or not seen["head"] else (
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
        # kept on the game, wherever the box is dragged
        bx = max(x0, min(l - e, x1 - self.WIDE))
        by = max(y0, min(t - e - 6 - self.TALL, y1 - self.TALL))
        system.place(self.wins["bar"], int(bx), int(by), self.WIDE, self.TALL)
        system.place(self.wins["corner"], int(r + e + 2), int(max(y0, t - e)), self.GRIP, self.GRIP)

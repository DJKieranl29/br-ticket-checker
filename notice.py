"""The small pop-ups over the game: there's an update, how the route went, and that the timetable needs reading."""
import time
import tkinter as tk
from datetime import datetime

import system
from store import passengers

BG, EDGE, INK, SOFT, HOT, QUIET, TILE = "#16181f", "#3a3e4c", "#f4f6fa", "#b0b6c4", "#7c5cff", "#2a2e3b", "#20232d"
GOOD, BAD = "#7fe0a3", "#ff8a8f"


class Pop:
    """A box that closes by itself, with a bar showing how long is left."""
    WIDE, STAYS = 290, 30

    def __init__(self, root, clock=time.monotonic):
        self.root, self.clock = root, clock
        self.win = self.since = None

    def open(self, title, game):
        """Returns (where to put things, a way to scale sizes)."""
        self.close()
        self.since, self.game = self.clock(), game
        k = self.k = max(.7, (game[3] - game[1]) / 1080)
        px = lambda n: round(n * k)
        w = self.win = tk.Toplevel(self.root, bg=EDGE)
        w.overrideredirect(True)
        w.geometry("10x10+-9000+-9000")
        w.pack_propagate(False)
        body = self.body = tk.Frame(w, bg=BG)
        body.pack(fill="both", expand=True, padx=1, pady=1)
        self.label(body, title, "semi", 17).pack(fill="x", padx=px(14), pady=(px(10), 0))
        self.thin = max(2, px(3))
        self.bar = tk.Frame(body, bg=HOT)
        # left out of screen grabs, so it can't get in the way of reading a ticket
        self.h = system.float_window(w, hidden=True)
        return body, px

    def label(self, parent, text, face, size, ink=INK, **more):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=ink, font=system.ui(face, -round(size * self.k)), anchor="w", bd=0, pady=0, **more)

    def button(self, row, text, colour, do):
        b = tk.Label(row, text=text, bg=colour, fg="white", cursor="hand2", font=system.ui("semi", -round(13 * self.k)),
                     padx=round(14 * self.k), pady=round(5 * self.k))
        b.pack(side="left", padx=(0, round(8 * self.k)))
        b.bind("<Button-1>", lambda e: do())
        return b

    def put(self, right=False):
        """Show it at the side of the game, as tall as it needs to be."""
        self.win.update_idletasks()
        x0, y0, x1, y1 = self.game
        gap, wide = round(8 * self.k), round(self.WIDE * self.k)
        tall = self.body.winfo_reqheight() + self.thin + round(12 * self.k)
        system.place(self.h, x1 - wide - gap if right else x0 + gap, y0 + round((y1 - y0) * (.2 if right else .3)), wide, tall)

    def run_down(self):
        """Move the bar along, and close when time's up."""
        if self.win:
            left = 1 - (self.clock() - self.since) / self.STAYS
            if left <= 0:
                self.close()
            else:
                self.bar.place(x=0, rely=1, y=-self.thin, height=self.thin, relwidth=left)

    def close(self):
        if self.win:
            self.win.destroy()
            self.win = None

    def dismiss(self):
        self.close()
        system.back_to_game()


class Update(Pop):
    AGAIN = 30 * 60                     # seconds until it's shown again

    def __init__(self, root, go, auto=True, clock=time.monotonic):
        super().__init__(root, clock)
        self.go, self.auto, self.last = go, auto, None      # last: when it last came up

    def tick(self, ready, quiet, game):
        """ready: the new version, if there is one. quiet: not now, there's a ticket open. game: where to show it."""
        if self.win:
            self.run_down()
        elif ready and not quiet and (self.last is None or self.clock() - self.last >= self.AGAIN):
            self.last = self.clock()
            body, px = self.open("Update ready", game)
            name = f"Version {ready.lstrip('v')} is out." if "." in ready else "There's a new version."
            self.label(body, name + (" It can take a minute." if self.auto else ""), "text", 13, SOFT).pack(fill="x", padx=px(14))
            row = tk.Frame(body, bg=BG)
            row.pack(fill="x", padx=px(14), pady=(px(10), 0))
            self.yes = self.button(row, "Update now" if self.auto else "Download", HOT, lambda: (self.dismiss(), self.go()))
            self.no = self.button(row, "Dismiss", QUIET, self.dismiss)
            self.put()


def length(s):
    return "-" if s is None else f"{int(s) // 60}:{int(s) % 60:02d}"


def totals(j, told=0):
    """What the summary says about a journey: [(what, how much, colour)]."""
    mean = lambda key: (lambda v: sum(v) / len(v) if v else None)([x[key] for x in j["stops"] if x[key]])
    took = (datetime.fromisoformat(j["seen"]) - datetime.fromisoformat(j["started"])).total_seconds()
    out = [("Points earned", f"{j['points']:,}" if "points" in j else "-", INK), ("Passengers", str(passengers(j)), INK),
           ("Valid", str(j["valid"]), GOOD), ("Invalid", str(j["invalid"]), BAD),
           ("Stops", str(len(j["stops"])), INK), ("Time", f"{round(took / 60)} min", INK),
           ("Average run", length(mean("run")), INK), ("Average guarding", length(mean("guarding")), INK)]
    if j.get("check"):
        out.append(("Couldn't read", str(j["check"]), INK))
    if told:
        out.append(("Told off", str(told), BAD))
    return out


class Summary(Pop):
    WIDE, STAYS = 330, 45

    def __init__(self, root, clock=time.monotonic):
        super().__init__(root, clock)
        self.shown, self.values, self.about = None, [], None

    def tick(self, j, told, quiet, game):
        """j: the journey that's just ended, if there is one. The points can arrive a little later, so it keeps up."""
        if j and j["started"] != self.shown and not quiet:
            self.shown = j["started"]
            self._show(j, totals(j, told), game)
        elif self.win:
            if j and (now := [v for _, v, _ in totals(j, told)]) != self.about and len(now) == len(self.values):
                self.about = now
                for label, v in zip(self.values, now):
                    label.config(text=v)
            self.run_down()

    def _show(self, j, what, game):
        body, px = self.open("Route complete", game)
        ends = " to ".join(x for x in (j.get("from"), j.get("to")) if x)
        self.label(body, ends or j["train"] or "Your last train", "text", 13, SOFT, wraplength=px(300), justify="left").pack(fill="x", padx=px(14))
        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x", padx=px(11), pady=(px(8), 0))
        self.values, self.about = [], [v for _, v, _ in what]
        for i, (name, value, ink) in enumerate(what):
            tile = tk.Frame(grid, bg=TILE)
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=px(3), pady=px(3))
            grid.columnconfigure(i % 2, weight=1, uniform="tile")
            v = self.label(tile, value, "semi", 19, ink)
            v.pack(fill="x", padx=px(10), pady=(px(5), 0))
            self.label(tile, name, "text", 12, SOFT).pack(fill="x", padx=px(10), pady=(0, px(6)))
            self.values.append(v)
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x", padx=px(14), pady=(px(8), 0))
        self.no = self.button(row, "Dismiss", QUIET, self.dismiss)
        self.put(True)


def scroll(sched):
    """(title, what to do) while the timetable hasn't been read in full."""
    n = len(sched.stops)
    if not n:
        return "Open the timetable", "It's at the bottom left. Then scroll it slowly from top to bottom, so every stop can be read."
    if sched.fits:
        return "Can't read every stop", f"{n} read so far. Keep the timetable open. If this stays, click the cog, then Debug."
    return "Scroll the timetable", f"{n} stop{'' if n == 1 else 's'} read so far. Scroll it slowly from top to bottom to get the rest."


class Scroll(Pop):
    """Stays until every stop has been read, or you dismiss it."""
    WIDE, WAITS, AGAIN = 300, 6, 5 * 60     # seconds before it comes up, and before it comes back once dismissed

    def __init__(self, root, clock=time.monotonic):
        super().__init__(root, clock)
        self.short, self.hidden, self.train = None, None, None      # short: since when stops have been missing

    def tick(self, sched, working, game):
        """working: you're on a train as its guard, not in a menu."""
        now = self.clock()
        if sched.complete or not working:
            self.close()
            self.short = None
            return
        if sched.train and sched.train != self.train:       # another train: a new timetable to read
            self.train, self.hidden = sched.train, None
        self.short = now if self.short is None else self.short
        if now - self.short < self.WAITS or self.hidden is not None and now - self.hidden < self.AGAIN:
            return
        title, text = scroll(sched)
        if not self.win or title != self.title:
            self.title = title
            body, px = self.open(title, game)
            self.text = self.label(body, text, "text", 13, SOFT, wraplength=px(270), justify="left")
            self.text.pack(fill="x", padx=px(14), pady=(px(2), 0))
            row = tk.Frame(body, bg=BG)
            row.pack(fill="x", padx=px(14), pady=(px(10), 0))
            self.no = self.button(row, "Dismiss", QUIET, self._hide)
            self.put()
        elif text != self.text.cget("text"):
            self.text.config(text=text)

    def _hide(self):
        self.hidden = self.clock()
        self.dismiss()

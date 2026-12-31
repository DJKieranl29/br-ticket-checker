"""How the overlay looks: the small panel over the game, and the window behind its cog."""
import tkinter as tk
import re
import webbrowser
from tkinter import filedialog, ttk

from PIL import Image, ImageDraw, ImageTk

import checker as c
import debug
import driver
import news
import system
import ui
import update
from paths import ASSETS
from store import passengers
from ui import font, glyph
from version import VERSION

CLEAR = (1, 2, 3)
BG, EDGE, INK, SOFT, FAINT = (22, 24, 31), (58, 62, 76), (244, 246, 250), (176, 182, 196), (122, 128, 144)
#        accent colour, icon
LOOKS = {"VALID": ((30, 158, 84), "\ue73e"), "INVALID": ((206, 48, 58), "\ue711"), "CHECK": ((206, 134, 16), "\ue7ba"),
         "STOP": ((214, 40, 48), "\ue7ba"), "SOON": ((206, 134, 16), "\ue7ba"), "IDLE": ((74, 82, 106), "\ue7c0"), "BUSY": ((84, 78, 150), "\ue721")}
WIDTH = 384
SAYS = {"VALID": (94, 230, 154), "INVALID": (255, 112, 120), "STOP": (255, 112, 120), "CHECK": (255, 194, 84)}     # the big word


def wrap(text, f, width):
    lines = [""]
    for word in text.split():
        trial = (lines[-1] + " " + word).strip()
        if lines[-1] and f.getlength(trial) > width:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def shade(colour, other, part):
    return tuple(round(a + (b - a) * part) for a, b in zip(colour, other))


def arrow(d, x, y, w, ink, width):
    d.line((x, y, x + w, y), fill=ink, width=width)
    d.line((x + w * .58, y - w * .34, x + w, y, x + w * .58, y + w * .34), fill=ink, width=width, joint="curve")


def keyed(d, x, y, text, f, small, z, ink):
    """A line of text with E and Q drawn as keys."""
    for word in text.split():
        if word.strip(",.") in ("E", "Q"):
            d.rounded_rectangle((x, y - 9 * z, x + 18 * z, y + 9 * z), 4 * z, fill=INK)
            d.text((x + 9 * z, y), word[0], font=small, fill=BG, anchor="mm")
            x += (24 if len(word) == 1 else 34) * z
        else:
            end = word[-1] in ",."                      # a gap does the job of the comma
            d.text((x, y), word.rstrip(",."), font=f, fill=ink, anchor="lm")
            x += f.getlength(word.rstrip(",.") + " ") + (8 * z if end else 0)


def render(kind, title, lines, part=None, k=1.0, buttons=True, flag=None, trip=None, flash=0, sell=False):
    """The panel as a picture, and where its buttons are: {name: (l, t, r, b)}.

    It's shaped like a ticket: a coloured stub you can read out of the corner of your eye, then the details.
    It stays dark on purpose. Orange and cream would be read as a real ticket, as it sits where they open.
    lines: "What: why" each. trip: (from, to, what sort of ticket). flash: 0 to 1, how lit up it is as it appears.
    sell: offer the roleplay ticket machine."""
    z = 2 * k                                       # drawn double size, then shrunk, for smooth edges
    accent, icon = LOOKS[kind]
    verdict = kind in ("VALID", "INVALID", "CHECK", "STOP")
    stub = 78 if verdict else 56
    left, edge = stub + 18, WIDTH - 16
    room = (edge - left) * z
    back = shade(BG, accent, .2 if verdict else .06)
    bright = shade(accent, (255, 255, 255), .45)
    soft = shade(SOFT, bright, .25 if verdict else 0)
    lit = shade(accent, (255, 255, 255), flash * .7)
    big, name, text = font("bold", (29 if verdict else 17) * z), font("semi", 14.5 * z), font("text", 13 * z)

    # what goes in it, top to bottom: (height, how to draw it)
    rows = []
    for line in wrap(title, big, room - (0 if verdict or not buttons else 44 * z)):
        rows.append((35 if verdict else 23, lambda y, line=line: d.text((left * z, y), line, font=big, fill=SAYS.get(kind, INK), anchor="lm")))
    tips = [l for l in lines if verdict and kind != "STOP" and l and ": " not in l]
    for line in [l for l in lines if l and l not in tips]:
        what, _, why = line.partition(": ") if verdict and kind != "STOP" else ("", "", line)
        if what:                                    # the part that's wrong, then why
            wide = name.getlength(what) + 9 * z
            said = wrap(why, text, room - wide)
            for i, bit in enumerate(said[:3]):
                def put(y, i=i, bit=bit, what=what, wide=wide):
                    if not i:
                        d.text((left * z, y), what, font=name, fill=INK, anchor="lm")
                    d.text((left * z + wide, y + .6 * z), bit, font=text, fill=shade(SOFT, INK, .5), anchor="lm")
                rows.append((21, put))
        else:
            for bit in wrap(why, text, room):
                rows.append((19, lambda y, bit=bit: d.text((left * z, y), bit, font=text, fill=soft, anchor="lm")))
    rows = rows[:7]
    if verdict and trip and trip[0] and trip[1]:
        a, b, sort = trip
        short = font("semi", 13 * z)

        def fit(t, most):
            while short.getlength(t) > most:
                t = t[:-2].rstrip() + "\u2026"
            return t
        first = fit(a, room * .46)

        def ends(y):
            d.text((left * z, y), first, font=short, fill=INK if kind == "VALID" else soft, anchor="lm")
            x = left * z + short.getlength(first) + 8 * z
            arrow(d, x, y + z, 12 * z, bright, max(2, round(1.6 * z)))
            d.text((x + 20 * z, y), fit(b, room - (x + 20 * z - left * z)), font=short, fill=INK if kind == "VALID" else soft, anchor="lm")
        rows.append((22, ends))
        if sort and kind == "VALID":
            rows.append((18, lambda y: d.text((left * z, y), wrap(sort, text, room)[0], font=text, fill=soft, anchor="lm")))
    tip = tips[-1] if tips else ""
    offer = 36 if sell and kind == "INVALID" else 0
    foot = (32 if tip else 0) + offer
    bar = 12 if part is not None else 0
    tall = max(84 if verdict else 60, 24 + sum(h for h, _ in rows))
    H, W = int((tall + foot + bar) * z), int(WIDTH * z)

    img = Image.new("RGB", (W, H), back)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, stub * z, H), fill=lit)
    y = (tall - sum(h for h, _ in rows)) / 2
    for h, put in rows:
        put((y + h / 2) * z)
        y += h
    if tip:
        d.rectangle((stub * z, tall * z, W, H), fill=shade(back, (0, 0, 0), .35))
        keyed(d, left * z, (tall + (foot - offer) / 2) * z, tip, font("semi", 13 * z), font("bold", 12 * z), z, INK)
    if bar:                                         # how far through the run
        t = (tall + foot - 3) * z
        d.rounded_rectangle((left * z, t, edge * z, t + 5 * z), 2.5 * z, fill=shade(back, (255, 255, 255), .14))
        if part > .01:
            d.rounded_rectangle((left * z, t, left * z + max(5 * z, room * min(1, part)), t + 5 * z), 2.5 * z, fill=bright)
    mid = (tall + foot + bar) / 2
    if verdict:
        d.ellipse(((stub / 2 - 25) * z, (mid - 25) * z, (stub / 2 + 25) * z, (mid + 25) * z), outline=shade(lit, (255, 255, 255), .55), width=round(2 * z))
    glyph(d, (stub / 2 * z, mid * z), icon, (31 if verdict else 23) * z, (255, 255, 255), lit)
    for i in range(int((tall + foot + bar - 22) // 7)):     # where the stub tears off
        at = (15 + i * 7) * z
        d.ellipse(((stub - 1.5) * z, at - 1.5 * z, (stub + 1.5) * z, at + 1.5 * z), fill=shade(BG, (0, 0, 0), .4))
    hot = {}
    if offer:                                       # sell them one, for roleplay
        t = tall + foot - offer
        d.rounded_rectangle((left * z, (t + 4) * z, edge * z, (t + 29) * z), 6 * z, fill=(255, 205, 0))
        d.text(((left + edge) / 2 * z, (t + 16.5) * z), "Sell them a ticket (roleplay)", font=name, fill=(18, 32, 74), anchor="mm")
        hot["sell"] = tuple(int(v * k) for v in (left, t + 4, edge, t + 29))
    if buttons and not verdict:
        for button, sign, x in (("settings", "\ue713", WIDTH - 44), ("close", "\ue711", WIDTH - 19)):
            glyph(d, (x * z, 18 * z), sign, 12 * z, FAINT, back)
            hot[button] = tuple(int(v * k) for v in (x - 12, 6, x + 12, 32))
    if verdict and kind != "STOP" and flag is not None:     # mark this one as wrong
        ink = (255, 196, 64) if flag else shade(FAINT, bright, .3)
        glyph(d, ((WIDTH - 23) * z, 21 * z), "\ue7c1", 14 * z, ink, back)
        d.text(((WIDTH - 36) * z, 21 * z), "Marked wrong" if flag else "Wrong?", font=font("text", 11.5 * z), fill=ink, anchor="rm")
        hot["flag"] = tuple(int(v * k) for v in (WIDTH - (130 if flag else 92), 6, WIDTH - 6, 40))
    small = img.resize((W // 2, H // 2), Image.LANCZOS)
    # the shape is cut out with hard edges: see-through needs the exact clear colour, not a blend with it
    mask = Image.new("L", (W, H), 0)
    m = ImageDraw.Draw(mask)
    m.rounded_rectangle((0, 0, W - 1, H - 1), 11 * z, fill=255)
    for y in (0, H):
        m.ellipse(((stub - 7) * z, y - 7 * z, (stub + 7) * z, y + 7 * z), fill=0)
    mask = mask.resize(small.size, Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
    solid = Image.new("RGB", small.size, CLEAR)
    solid.paste(small, mask=mask)
    return solid, hot


def clock(s):
    return "" if s is None else f"{int(s) // 60}:{int(s) % 60:02d}"


def corrected(names, reads, right):
    """Station names already corrected, plus this one, for every way it has been read."""
    names = {k: right if v in reads else v for k, v in names.items()}
    names.update({c.norm(r): right for r in reads if c.norm(r) != c.norm(right)})
    return {k: v for k, v in names.items() if k != c.norm(right)}


class Window:
    """Journeys, timings and settings. An ordinary window, so it can sit on another monitor."""
    PAGE, CARD, FIELD, INK, SOFT, HOT, GREY = ui.PAGE, ui.CARD, "#0f1117", ui.INK, ui.SOFT, ui.HOT, ui.RAISED
    PAGES = (("Tickets", "\ue8ec"), ("Journeys", "\ue7c0"), ("Timings", "\ue916"), ("Tutorials", "\ue7be"), ("Debug", "\ue721"), ("Settings", "\ue713"),
             ("Changelog", "\ue81c"), ("Credits", "\ue946"))

    def __init__(self, root, settings, journeys, times, new_train, tickets=None, updates=None, table=None, finder=None, restart=None):
        self.restart, self.shortcuts, self.teach = restart, None, None
        self.chime = driver.Chime(root, settings)
        self.root, self.settings, self.journeys, self.times, self.new_train = root, settings, journeys, times, new_train
        self.tickets, self.seen, self.only_wrong = tickets, None, False
        self.updates, self.table, self.finder = updates, table, finder
        self.win, self.changes = None, news.Changelog()

    def show(self, tab=None):
        """tab: the one to open at."""
        if self.win and self.win.winfo_exists():
            if tab:
                self.book.select(self.tabs[tab])
            self.refresh()
            self.win.deiconify(); self.win.lift(); self.win.focus_force()
            return
        w = self.win = tk.Toplevel(self.root)
        w.withdraw()                                # until it is styled
        w.title("Ticket checker")
        w.configure(bg=self.PAGE)
        w.geometry(f"{min(1200, w.winfo_screenwidth() - 40)}x{min(820, w.winfo_screenheight() - 90)}")
        w.minsize(1180, 600)
        self._style(w)
        badge = Image.new("RGBA", (128, 128))
        d = ImageDraw.Draw(badge)
        d.rounded_rectangle((0, 0, 127, 127), 36, fill=self.HOT)
        glyph(d, (64, 64), "\ue7c0", 72, "white", self.HOT)
        self.badge = ImageTk.PhotoImage(badge.resize((64, 64), Image.LANCZOS), master=w)
        book = self.book = ui.Book(w, "Ticket checker", f"Version {VERSION}", badge, self.refresh)
        book.pack(fill="both", expand=True)
        if self.restart:                            # under the menu, so it's there on every page
            b = ui.Button(book.menu, "Restart")
            b.bind("<Button-1>", lambda e: (b.config(text="Restarting..."), b.unbind("<Button-1>"), b.after(150, self.restart)))
            b.pack(side="bottom", pady=(0, 18))
        modes = tk.Frame(book.menu, bg=ui.SIDE)         # and guard or driver
        modes.pack(side="bottom", pady=(0, 12))
        both = [(m, ui.Button(modes, m, lambda m=m: self.settings.set("mode", m), size=9, padx=14)) for m in self.settings.MODES]
        for _, b in both:
            b.pack(side="left", padx=2)

        def paint():
            for m, b in both:
                on = self.settings["mode"] == m
                b.config(bg=self.HOT if on else self.GREY, fg="white" if on else self.SOFT)
            modes.after(300, paint)
        paint()
        w.update_idletasks()
        system.dark_bar(w)
        w.iconphoto(False, self.badge)
        self.tabs = {name: book.add(name, sign) for name, sign in self.PAGES}
        for name, page in self.tabs.items():
            getattr(self, "_" + name.lower())(page)
        book.select(self.tabs[tab or "Tickets"])
        w.deiconify()
        w.after(1500, self._watch)

    def _style(self, w):
        """The lists and scrollbars."""
        st = ttk.Style(w)
        st.theme_use("clam")
        flat = dict(background=self.CARD, bordercolor=self.CARD, lightcolor=self.CARD, darkcolor=self.CARD, borderwidth=0)
        st.configure("Treeview", **flat, fieldbackground=self.CARD, foreground=self.INK, relief="flat", font=system.ui("text", 10), rowheight=32)
        st.configure("Treeview.Heading", **flat, foreground=self.SOFT, relief="flat", font=system.ui("semi", 9), padding=(4, 6))
        st.map("Treeview.Heading", background=[("active", self.CARD)])
        st.map("Treeview", background=[("selected", ui.HOT_SOFT)], foreground=[("selected", self.INK)])
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        # a slim bar without arrows, there only when it's needed
        st.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})]})])
        st.configure("Vertical.TScrollbar", background="#3a3f50", troughcolor=self.CARD, bordercolor=self.CARD, lightcolor="#3a3f50",
                     darkcolor="#3a3f50", borderwidth=0, width=8, arrowsize=8, gripcount=0)
        gone = [("disabled", self.CARD), ("active", "#545b72")]
        st.map("Vertical.TScrollbar", background=gone, lightcolor=gone, darkcolor=gone)

    def _table(self, parent, cols, height=8):
        f = tk.Frame(parent, bg=self.CARD)
        t = ttk.Treeview(f, columns=[c for c, _, _ in cols], show="headings", height=height, selectmode="browse")
        for c, width, side in cols:
            t.heading(c, text=c, anchor=side)
            t.column(c, width=width, anchor=side, stretch=True)
        bar = ttk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        return f, t

    def _title(self, parent, text, under=""):
        """The top of a page. Returns the row, for buttons on the right, and the line underneath."""
        row = tk.Frame(parent, bg=self.PAGE)
        row.pack(fill="x", pady=(0, 14))
        words = tk.Frame(row, bg=self.PAGE)
        words.pack(side="left")
        tk.Label(words, text=text, bg=self.PAGE, fg=self.INK, font=system.ui("semi", 20), anchor="w", bd=0).pack(fill="x")
        line = tk.Label(words, text=under, bg=self.PAGE, fg=self.SOFT, font=system.ui("text", 10), anchor="w", bd=0)
        line.pack(fill="x")
        return row, line

    def _card(self, parent, text="", grow=False, gap=12):
        """A box on a page, with a heading. Returns (its inside, the heading)."""
        card = ui.Card(parent)
        card.pack(fill="both" if grow else "x", expand=grow, pady=(0, gap))
        head = tk.Label(card.body, text=text, bg=self.CARD, fg=self.INK, font=system.ui("semi", 12), anchor="w", bd=0)
        if text:
            head.pack(fill="x", pady=(0, 6))
        return card.body, head

    def _tickets(self, f):
        top, _ = self._title(f, "Tickets", "Everything you've checked, newest first. Pick one to see what was read.")

        def flip():
            self.only_wrong = not self.only_wrong
            self._fill_tickets()
        self.filter = ui.Button(top, "Only mistakes", flip)
        self.filter.pack(side="right")
        row, self.sums = ui.stats(f, ("Checked", self.INK), ("Valid", ui.GOOD), ("Invalid", ui.BAD), ("Marked wrong", ui.SOSO), ("Told off by the game", ui.SOSO))
        row.pack(fill="x", pady=(0, 12))
        low = ui.Card(f)
        low.pack(side="bottom", fill="x")
        low = low.body
        card, _ = self._card(f, grow=True)
        box, self.list = self._table(card, (("Time", 80, "w"), ("From", 130, "w"), ("To", 130, "w"), ("Ticket", 155, "w"),
                                            ("Result", 70, "w"), ("Why", 245, "w"), ("Marked", 150, "w")), 5)
        box.pack(fill="both", expand=True)
        self.list.tag_configure("INVALID", foreground=ui.BAD)
        self.list.tag_configure("VALID", foreground=ui.GOOD)
        self.list.tag_configure("CHECK", foreground=ui.SOSO)
        self.list.bind("<<TreeviewSelect>>", lambda e: self._ticket())
        # the picture, beside what was read and how to mark it
        self.shot = tk.Label(low, bg=self.FIELD, cursor="hand2", bd=0)
        self.shot.pack(side="left")
        self.shot.bind("<Button-1>", lambda e: self._open())
        side = tk.Frame(low, bg=self.CARD)
        side.pack(side="left", fill="both", expand=True, padx=(16, 0))
        self.about = tk.Label(side, bg=self.CARD, fg=self.SOFT, font=system.ui("text", 9), justify="left", anchor="nw", wraplength=420)
        self.about.pack(fill="x")
        row = tk.Frame(side, bg=self.CARD)
        row.pack(side="bottom", fill="x")
        self.note = tk.Entry(row, bg=self.FIELD, fg=self.INK, insertbackground=self.INK, relief="flat", font=system.ui("text", 10))
        self.note.pack(fill="x", ipady=6)
        for ev in ("<Return>", "<FocusOut>"):
            self.note.bind(ev, lambda e: self._note())
        tk.Label(side, text="What did it get wrong? (saves by itself)", bg=self.CARD, fg=self.SOFT,
                 font=system.ui("text", 9), anchor="w").pack(side="bottom", fill="x", pady=(8, 2))
        marks = tk.Frame(side, bg=self.CARD)
        marks.pack(side="bottom", fill="x", pady=(8, 0))
        self.marks = {}
        for text in ("It was right", *(self.tickets.WRONG if self.tickets else ())):
            b = ui.Button(marks, text, size=9, padx=9, pady=5)
            b.pack(side="left", padx=(0, 5))
            b.bind("<Button-1>", lambda e, v="" if text == "It was right" else text: self._mark(v))
            self.marks["" if text == "It was right" else text] = b
        self.tell = ui.Button(marks, "Report it", self._report, bg=self.HOT, size=9, padx=9, pady=5)
        self.tell.pack(side="right")
        self.picked = None

    def _fill_tickets(self):
        if not self.tickets:
            return
        with self.tickets.lock:
            every = [dict(t) for t in reversed(self.tickets.all)]
            self.seen = self.tickets.version
        wrong = [t for t in every if t["wrong"] or t.get("game")]
        told = sum(bool(t.get("game")) for t in every)
        won = [t["verdict"] for t in every]
        for box, n in zip(self.sums, (len(every), won.count("VALID"), won.count("INVALID"), sum(bool(t["wrong"]) for t in every), told)):
            box.set(f"{n:,}")
        self.filter.config(bg=self.HOT if self.only_wrong else self.GREY, fg="white" if self.only_wrong else self.INK)
        at, keep = self.list.yview()[0], self.picked
        self.list.delete(*self.list.get_children())
        for t in wrong if self.only_wrong else every:
            when = t["at"][11:16] if t["at"][:10] == every[0]["at"][:10] else f"{t['at'][8:10]}/{t['at'][5:7]} {t['at'][11:16]}"
            self.list.insert("", "end", iid=t["id"], tags=(t["verdict"],), values=(
                when, t["from"], t["to"], t["kind"] or ("None shown" if any("No ticket" in w for w in t["why"]) else "Not read"),
                t["verdict"], "; ".join(t["why"]),
                " / ".join(x for x in (t["wrong"], (t.get("game") or {}).get("title", "").replace("Ticket ", "")) if x)))
        rows = self.list.get_children()
        if rows:
            follow = at == 0 and keep not in rows
            self.list.selection_set(rows[0] if follow or keep not in rows else keep)
            self.list.yview_moveto(at)
        else:
            self.picked = None
        self._ticket()

    def _ticket(self):
        if not self.tickets:
            return
        pick = self.list.selection()
        t = self.tickets.get(pick[0]) if pick else None
        changed = (t and t["id"]) != self.picked
        if changed and self.picked:
            self._note()                                # keep what was typed for the last one
        self.picked = t and t["id"]
        for v, b in self.marks.items():
            on = t is not None and t["wrong"] == v
            b.config(bg=self.HOT if on else self.GREY, fg="white" if on else self.SOFT)
        if changed or t is None:
            self.note.delete(0, "end")
            self.note.insert(0, t["note"] if t else "")
        pic = Image.new("RGB", (400, 225), self.FIELD)
        try:
            with Image.open(self.tickets.folder / t["shot"]) as full:
                pic = full.convert("RGB").resize((400, 225), Image.LANCZOS)
        except (OSError, TypeError):
            pass
        self.pic = ImageTk.PhotoImage(pic, master=self.win)
        self.shot.config(image=self.pic)
        if not t:
            self.about.config(text="Tickets show up here as you check them.")
            return
        card = f"{t['card'] or 'none shown'}" + (f", until {t['card_until']}" if t["card_until"] else "")
        lines = [f"{t['verdict']}" + (f": {'; '.join(t['why'])}" if t["why"] else ""),
                 f"Read as: {t['kind'] or '?'}, {t['from'] or '?'} to {t['to'] or '?'}, { {'on': 'valid on', 'until': 'valid until'}.get(t.get('dated'), 'dated')} {t['day'] or '?'}",
                 f"Fourthcard: ticket says {t['discount'] or 'none'}, card {card}",
                 f"Allowed then: {', '.join(t['allowed']) or '?'}" + (" (First Class area)" if t["first_area"] else "")]
        if game := t.get("game"):
            lines.insert(1, f"The game said: {game['title']}. {', '.join(game['why'])}".rstrip(". ") + ".")
        self.about.config(text="\n".join(lines))

    def _mark(self, wrong):
        if self.picked:
            self.tickets.mark(self.picked, wrong)
            self._fill_tickets()

    def _note(self):
        t = self.picked and self.tickets.get(self.picked)
        text = self.note.get().strip()
        if t and text != t["note"]:
            self.tickets.mark(self.picked, None if t["wrong"] or not text else "Something else", text)

    def _report(self):
        """Open the report page with this ticket filled in, and its picture ready to drag in."""
        t = self.picked and self.tickets.get(self.picked)
        got = news.report(t or None, t and t["shot"] and self.tickets.folder / t["shot"])
        self.tell.config(text="Drag the picture in" if got else "Add a picture if you can")
        self.tell.after(6000, lambda: self.tell.config(text="Report it"))

    def _open(self):
        f = self.picked and self.tickets.folder / f"{self.picked}.webp"
        if f and f.exists():
            system.open_file(f)

    def _watch(self):
        """Add new tickets while the window is open, but not while a note is being typed."""
        if not (self.win and self.win.winfo_exists()):
            return
        if self.tickets and self.seen != self.tickets.version and self.win.focus_get() is not self.note:
            self._fill_tickets()
        self.win.after(1500, self._watch)

    def _journeys(self, f):
        self._title(f, "Journeys", "Every train you've worked, newest first. Pick one to see its stops.")
        row, self.score = ui.stats(f, ("Passengers checked", self.INK), ("Journeys", self.INK), ("Most on one journey", ui.GOOD),
                                   ("Your points", self.INK), ("Earned since opening", ui.GOOD))
        row.pack(fill="x", pady=(0, 12))
        card, _ = self._card(f, "Past journeys", True)
        box, self.trips = self._table(card, (("When", 105, "w"), ("Train", 115, "w"), ("From", 115, "w"), ("To", 115, "w"),
                                             ("Stops", 44, "e"), ("Passengers", 76, "e"), ("Valid", 42, "e"), ("Invalid", 50, "e"),
                                             ("Avg run", 55, "e"), ("Avg guarding", 84, "e"), ("Points", 50, "e")), 6)
        box.pack(fill="both", expand=True)
        card, self.which = self._card(f, "Stops", True, 0)
        self.people = tk.Label(card, bg=self.CARD, fg=self.SOFT, font=system.ui("text", 10), anchor="w", bd=0)
        self.people.pack(fill="x", pady=(0, 4))
        box, self.stops = self._table(card, (("Arrived", 80, "w"), ("Station", 260, "w"),
                                             ("Run to here", 110, "e"), ("Guarding", 110, "e")), 4)
        box.pack(fill="both", expand=True)
        self.trips.bind("<<TreeviewSelect>>", lambda e: self._stops())

    def _timings(self, f):
        self._title(f, "Timings", "How long things usually take, learned as you play.")
        card, _ = self._card(f, "Runs between stations, longest first", True)
        box, self.runs = self._table(card, (("From", 220, "w"), ("To", 220, "w"), ("Usual time", 90, "e"),
                                            ("Fastest", 80, "e"), ("Slowest", 80, "e"), ("Timed", 60, "e")), 6)
        box.pack(fill="both", expand=True)
        card, _ = self._card(f, "Guarding at each station", True, 0)
        box, self.guard = self._table(card, (("Station", 300, "w"), ("Usual time", 90, "e"), ("Fastest", 80, "e"),
                                             ("Slowest", 80, "e"), ("Timed", 60, "e")), 5)
        box.pack(fill="both", expand=True)

    def _button(self, parent, text, do, hot=False):
        return ui.Button(parent, text, do, bg=self.HOT if hot else self.GREY)

    def _debug(self, f):
        """Is it reading everything, and what to do if not."""
        def text(card, s):
            l = tk.Label(card, text=s, bg=self.CARD, fg=self.SOFT, font=system.ui("text", 10), anchor="w", justify="left", wraplength=860)
            l.pack(fill="x", pady=(0, 10))
        self._title(f, "Debug", "Is it reading something wrong, or not at all?")
        card, _ = self._card(f, "See what it sees")
        text(card, "This shows where it's looking, over the game, and what it reads there. Pick the timetable, ticket, valid types, buttons, "
                   "message or points. If one is wrong, press Draw it and draw a box round the real thing. It remembers from then on.")
        r = tk.Frame(card, bg=self.CARD)
        r.pack(fill="x")

        def go():
            self.finder.show(not self.finder.on)
            if self.finder.on:
                self.win.iconify()                      # out of the way of the game
        self.debug = self._button(r, "", go, True)
        self.debug.pack(side="left")
        if self.teach:
            self._button(r, "Show me how", lambda: self.teach("If you've moved your HUD")).pack(side="right")
        self.state = tk.Label(r, bg=self.CARD, fg=self.INK, font=system.ui("text", 10), anchor="w")
        self.state.pack(side="left", padx=14)
        card, _ = self._card(f, "Timetable stops it has read", True, 0)
        text(card, "Is a station's name wrong? Click it, type the right name and press Save. It will know that station from then on.")
        low = tk.Frame(card, bg=self.CARD)
        low.pack(side="bottom", fill="x", pady=(12, 0))
        box, self.calls = self._table(card, (("Time", 80, "w"), ("Station", 300, "w"), ("Also read as", 400, "w")), 6)
        box.pack(fill="both", expand=True)
        self.right = tk.Entry(low, bg=self.FIELD, fg=self.INK, insertbackground=self.INK, relief="flat", font=system.ui("text", 11), width=34)
        self.right.pack(side="left", ipady=6)
        self._button(low, "Save", self._rename, True).pack(side="left", padx=8)
        self._button(low, "Forget all corrections", lambda: self._names({})).pack(side="right")
        self._button(low, "Still wrong? Send me a picture", news.report).pack(side="right", padx=8)
        self.right.bind("<Return>", lambda e: self._rename())
        self.calls.bind("<<TreeviewSelect>>", lambda e: self._pick())
        self.listed = None
        self._calls()

    def _calls(self):
        """Keep the list and the state up to date while the window is open."""
        if not (self.table and self.win and self.win.winfo_exists()):
            return
        said, colour = debug.verdict(self.table) if self.table.box else ("Waiting for Roblox", self.SOFT)
        self.state.config(text=said, fg=colour)
        self.debug.config(text="Hide it" if self.finder.on else "Show it over the game")
        now = self.table.now
        rows = [(t, now.rows[t].name, ", ".join(sorted(now.rows[t].reads - {now.rows[t].name}))) for t in now._times()]
        if rows != self.listed:
            keep, self.listed = self.calls.selection(), rows
            self.calls.delete(*self.calls.get_children())
            for t, name, also in rows:
                self.calls.insert("", "end", iid=str(t), values=(f"{t // 60:02d}:{t % 60:02d}", name, also))
            if keep and self.calls.exists(keep[0]):
                self.calls.selection_set(keep[0])
        self.calls.after(600, self._calls)

    def _pick(self):
        row = self.table.now.rows.get(int(self.calls.selection()[0])) if self.calls.selection() else None
        if row:
            self.right.delete(0, "end")
            self.right.insert(0, row.name)

    def _rename(self):
        row = self.table.now.rows.get(int(self.calls.selection()[0])) if self.calls.selection() else None
        name = " ".join(self.right.get().split())
        if row and len(c.norm(name)) > 2:
            self._names(corrected(self.settings["names"], row.reads | {row.name}, name))

    def _names(self, names):
        self.settings.set("names", names)
        c.Schedule.fix = names
        c.stations.add(names.values())
        self.table.reset.set()                          # read it again with the right names

    def _changelog(self, f):
        top, self.source = self._title(f, "Changelog")
        self._button(top, "Report a problem", news.report, True).pack(side="right")
        self._button(top, "See it on GitHub", lambda: webbrowser.open(news.RELEASES)).pack(side="right", padx=8)
        box, _ = self._card(f, grow=True, gap=0)
        t = self.log = tk.Text(box, bg=self.CARD, fg="#d3d8e4", font=system.ui("text", 11), relief="flat", bd=0, wrap="word",
                               highlightthickness=0, cursor="arrow", spacing2=3, padx=0, width=10, height=10)
        bar = ttk.Scrollbar(box, command=t.yview)
        t.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.tag_configure("version", font=system.ui("semi", 17), foreground=self.INK, spacing1=18, spacing3=4)
        t.tag_configure("date", font=system.ui("text", 10), foreground=self.SOFT)
        t.tag_configure("yours", font=system.ui("semi", 10), foreground="#7fe0a3")
        t.tag_configure("later", font=system.ui("semi", 10), foreground="#ffc861")
        t.tag_configure("item", lmargin1=2, lmargin2=18, spacing1=3, spacing3=5, rmargin=40)
        t.tag_configure("bold", font=system.ui("semi", 11), foreground=self.INK)
        self.logged = None
        self.changes.load()
        self._changed()

    def _changed(self):
        """Write out the changelog, again whenever a newer copy has loaded."""
        if not (self.win and self.win.winfo_exists()):
            return
        ch = self.changes
        self.source.config(text="Getting the latest from GitHub..." if ch.busy else "Straight from GitHub" if ch.live
                           else "Couldn't reach GitHub, so this is the one that came with your version")
        if self.logged != ch.version:
            self.logged = ch.version
            t = self.log
            t.config(state="normal")
            t.delete("1.0", "end")
            for version, date, items in ch.all:
                t.insert("end", version, "version", f"   {date}", ("version", "date"))
                mine, this = update.number(VERSION), update.number(version)
                if this >= mine:
                    t.insert("end", "   You have this one" if this == mine else "   Not on your PC yet: see Settings", ("version", "yours" if this == mine else "later"))
                t.insert("end", "\n")
                for item in items:
                    t.insert("end", "\u2022  ", "item")
                    for i, bit in enumerate(re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", item).split("**")):
                        t.insert("end", bit, ("item", "bold") if i % 2 else "item")
                    t.insert("end", "\n")
            t.config(state="disabled")
        self.log.after(500, self._changed)

    def _tutorials(self, f):
        """All of them, to do again whenever you like."""
        import tutorial                                 # it uses this file too
        self._title(f, "Tutorials", "Do any of these again whenever you like. They open over the game, and nothing in them touches it.")
        f, self.views = self._scrolls(f), []
        for mode, step, text in (("How to guard", 5, "A whole stop from start to finish: getting to your local door, the platform, the doors, the orange lights and the driver."),
                                 ("Guard", 3, "How the ticket checker works: your panel, the timetable, and what each result means."),
                                 ("Driver", 1, "How driver mode works: the card that comes up near a station, its colours, and how early you see it."),
                                 (tutorial.MOVED_, 0, "Show it where things are now, if you've moved the points, timetable or anything else on your screen.")):
            card, _ = self._card(f)
            lesson = tutorial.lesson(mode, self.settings)
            lesson.at = step
            l, t, r, b = tutorial.SCENE
            view = tutorial.draw(lesson, 1)[0].crop((l, t, r, b))
            self.views.append(ImageTk.PhotoImage(view.resize((round(view.width * .4), round(view.height * .4)), Image.LANCZOS), master=self.win))
            tk.Label(card, image=self.views[-1], bg=self.CARD, bd=0).pack(side="left")
            self._button(card, "Start", lambda mode=mode: self.teach and self.teach(mode), True).pack(side="right", padx=(16, 6))
            words = tk.Frame(card, bg=self.CARD)
            words.pack(side="left", fill="x", expand=True, padx=(20, 0))
            tk.Label(words, text=f"{mode} mode" if mode in self.settings.MODES else mode, bg=self.CARD, fg=self.INK, font=system.ui("semi", 14), anchor="w", bd=0).pack(fill="x")
            tk.Label(words, text=text, bg=self.CARD, fg=self.SOFT, font=system.ui("text", 10), anchor="w", justify="left", wraplength=400, bd=0).pack(fill="x", pady=(4, 0))

    def _credits(self, f):
        card = ui.Card(f)
        card.pack(fill="both", expand=True)
        mid = tk.Frame(card.body, bg=self.CARD)
        mid.place(relx=.5, rely=.5, anchor="center")
        logo = Image.open(ASSETS / "logo.png").convert("RGBA")
        logo.thumbnail((220, 220), Image.LANCZOS)
        self.logo = ImageTk.PhotoImage(logo, master=self.win)
        tk.Label(mid, image=self.logo, bg=self.CARD, bd=0).pack(pady=(0, 18))
        tk.Label(mid, text="Made by Kieranl29 Productions", bg=self.CARD, fg=self.INK, font=system.ui("semi", 18)).pack()
        tk.Label(mid, text=f"Ticket checker {VERSION}", bg=self.CARD, fg=self.SOFT, font=system.ui("text", 10)).pack(pady=(4, 16))
        self._button(mid, "kl29.co.uk", lambda: webbrowser.open("https://kl29.co.uk"), True).pack()
        more = tk.Frame(mid, bg=self.CARD)
        more.pack(pady=(10, 0))
        self._button(more, "GitHub", lambda: webbrowser.open(news.HOME)).pack(side="left", padx=4)
        self._button(more, "Report a problem", news.report).pack(side="left", padx=4)
        tk.Label(mid, text="Found a mistake? Please add a picture. It's the quickest way for me to fix it.", bg=self.CARD,
                 fg=self.SOFT, font=system.ui("text", 10)).pack(pady=(10, 0))

    def _scrolls(self, f):
        """A frame that scrolls when there's more in it than fits."""
        cv = tk.Canvas(f, bg=self.PAGE, bd=0, highlightthickness=0)
        bar = ttk.Scrollbar(f, command=cv.yview)
        cv.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y", padx=(8, 0))
        cv.pack(side="left", fill="both", expand=True)
        inside = tk.Frame(cv, bg=self.PAGE)
        at = cv.create_window(0, 0, window=inside, anchor="nw")
        inside.bind("<Configure>", lambda e: cv.configure(scrollregion=(0, 0, e.width, e.height + 14)))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(at, width=e.width))

        def wheel(e):
            if f.winfo_ismapped() and cv.yview() != (0.0, 1.0):
                cv.yview_scroll((-1 if e.delta > 0 else 1) * 2, "units")
        cv.configure(yscrollincrement=20)
        self.win.bind("<MouseWheel>", wheel)            # everything in the window passes it up to here
        return inside

    def _settings(self, f):
        self._title(f, "Settings", "Changes save by themselves.")
        s, f, card = self.settings, self._scrolls(f), None

        def group(text):
            nonlocal card
            card = self._card(f, text)[0]

        def row(text):
            r = tk.Frame(card, bg=self.CARD)
            r.pack(fill="x", pady=5)
            tk.Label(r, text=text, bg=self.CARD, fg=self.INK, font=system.ui("text", 10), anchor="w", bd=0).pack(side="left")
            return r

        def switch(key, text):
            ui.Switch(row(text), lambda: s[key], lambda: s.set(key, not s[key])).pack(side="right")

        def own():
            """The row for a sound of your own."""
            r = row("")
            name = r.winfo_children()[0]
            pick, test, ours = (ui.Button(r, t, size=9, padx=12, pady=5) for t in ("Choose a file", "Test", "Use the original"))

            def paint(wrong=""):
                mine = s["driver_tune"]
                mine = mine if len(mine) < 44 else mine[:41] + "..."
                name.config(text=wrong or (f"Your sound: {mine}" if mine else "Your own sound, a .wav or .mp3. It stops after 15 seconds"),
                            fg="#ff8a8f" if wrong else self.INK)
                for b in (ours, pick, test):
                    b.pack_forget()
                for b in (test, pick) + ((ours,) if mine else ()):
                    b.pack(side="right", padx=(4, 0))

            def choose():
                path = filedialog.askopenfilename(parent=self.win, title="Choose a sound", filetypes=[("Sounds", "*.wav *.mp3")])
                if path:
                    wrong = self.chime.use(path)
                    paint(wrong)
                    if not wrong:
                        self.chime.play()
            pick.bind("<Button-1>", lambda e: choose())
            test.bind("<Button-1>", lambda e: self.chime.play())
            ours.bind("<Button-1>", lambda e: (self.chime.ours(), paint()))
            paint()

        def choice(key, text, options, say=str):
            r, made = row(text), []

            def paint():
                for v, b in made:
                    b.config(bg=self.HOT if s[key] == v else self.GREY, fg="white" if s[key] == v else self.SOFT)
            for v in reversed(options):
                b = ui.Button(r, say(v), size=9, padx=10, pady=5)
                b.bind("<Button-1>", lambda e, v=v: (s.set(key, v), paint()))
                b.pack(side="right", padx=(4, 0))
                made.append((v, b))
            paint()
            if key == "mode":                           # it can be changed from the side menu too
                def follow():
                    paint()
                    r.after(400, follow)
                follow()

        group("What you're doing")
        choice("mode", "Mode. It asks each time it starts, and you can switch whenever you like", s.MODES)
        group("Driver mode")
        choice("driver_near", "Show the card this many miles from a station", s.NEAR, lambda v: f"{v:g}")
        choice("driver_place", "Where it goes", s.SIDES)
        choice("driver_size", "Size", list(s.SIZES))
        switch("driver_pass", "Show it for stations you're only passing")
        switch("driver_sound", "Play a sound when it comes up")
        own()
        switch("driver_platform", "Show the platform")
        switch("driver_time", "Show when it's due, and how long you've got or how late you are")
        switch("driver_then", "Show the station after")
        switch("driver_switch", "Keep a small button on screen to switch back to guard")
        group("Sounds")
        switch("sound_valid", "Beep when a ticket is valid")
        switch("sound_invalid", "Beep when a ticket is invalid")
        group("Showing what's wrong")
        switch("boxes", "Boxes around what's wrong")
        switch("arrow", "Arrow from the cursor to the box")
        switch("pulse", "Pulse when a box appears")
        choice("colour", "Box and arrow colour", list(s.COLOURS))
        switch("keys", "Keys: E to accept, reject or kick, Q to cancel")
        switch("hint", "Remind me of the keys if I'm on a ticket for a while")
        group("Roleplay")
        switch("sell", "Ticket machine: sell passengers a new ticket if theirs is invalid. Just for fun, you don't earn anything")
        group("Panel and journey")
        choice("place", "Panel position", s.PLACES)
        switch("advice", "Say when to check tickets")
        switch("scroll", "Remind me to scroll the timetable until every stop is read")
        switch("summary", "Summary of the trip at the end of each route")
        switch("guard", "Stop me checking tickets while guarding")
        switch("sound_alarm", "Alarm sound if I try")
        choice("back", "Be back at the doors this long before arriving", s.BACK, lambda v: f"{v}s")
        b = ui.Button(row("Changed to a different service?"), "New train", size=9, padx=12, pady=5)
        b.bind("<Button-1>", lambda e: (self.new_train(), b.config(text="Done"), b.after(1200, lambda: b.config(text="New train"))))
        b.pack(side="right")
        if self.shortcuts:
            b = ui.Button(row("Shortcut on your desktop or " + ("Dock" if system.MAC else "taskbar")), "Add one", size=9, padx=12, pady=5)
            b.bind("<Button-1>", lambda e: self.shortcuts())
            b.pack(side="right")
        if not self.updates:
            return
        group("Updates")
        auto, can = self.updates.updater.auto, self.updates.updater.can
        switch("updates", "Update by itself, when it starts or once Roblox is closed" if auto else "Look for updates")
        r = row("")
        say, go = r.winfo_children()[0], ui.Button(r, size=9, padx=12, pady=5)
        go.pack(side="right")
        go.bind("<Button-1>", lambda e: self.updates.asked.set() if not self.updates.ready
                else self.updates.now() if can else webbrowser.open(update.PAGE))

        def paint():
            up = self.updates
            say.config(text=f"Version {up.version or '...'}" + (f". {up.said}" if up.said else ""), fg=self.SOFT)
            go.config(text=("Update now" if can else "Download") if up.ready else "Check now", bg=self.HOT if up.ready else self.GREY, fg="white" if up.ready else self.INK)
            say.after(500, paint)
        paint()

    def refresh(self):
        if not (self.win and self.win.winfo_exists()):
            return
        self._fill_tickets()
        mean = lambda v: clock(sum(v) / len(v)) if v else ""
        with self.journeys.lock:
            every = [(i, dict(j, stops=[dict(x) for x in j["stops"]])) for i, j in enumerate(self.journeys.all)][::-1]
            now, earned = self.journeys.points, self.journeys.earned
        crowds = [passengers(j) for _, j in every]
        for box, n in zip(self.score, (sum(crowds), len(every), max(crowds, default=0), now, None if now is None else earned)):
            box.set("-" if n is None else f"{n:,}")
        keep = self.trips.selection()
        self.shown = {str(i): j for i, j in every}
        self.trips.delete(*self.trips.get_children())
        for i, j in every:
            when = f"{j['started'][8:10]}/{j['started'][5:7]} at {j['started'][11:16]}"
            self.trips.insert("", "end", iid=str(i), values=(
                when, j["train"] or "Unknown", *self._ends(j), len(j["stops"]), passengers(j), j["valid"], j["invalid"],
                mean([x["run"] for x in j["stops"] if x["run"]]), mean([x["guarding"] for x in j["stops"] if x["guarding"]]),
                f"{j['points']:,}" if "points" in j else ""))
        pick = keep[0] if keep and keep[0] in self.shown else (str(every[0][0]) if every else None)
        if pick:
            self.trips.selection_set(pick)
        self._stops()

        mid = lambda v: sorted(v)[len(v) // 2]
        self.runs.delete(*self.runs.get_children())
        for key, v in sorted(dict(self.times.data["runs"]).items(), key=lambda kv: -mid(kv[1])):
            self.runs.insert("", "end", values=(*key.split(" > "), clock(mid(v)), clock(min(v)), clock(max(v)), len(v)))
        self.guard.delete(*self.guard.get_children())
        for key, v in sorted(dict(self.times.data["guarding"]).items(), key=lambda kv: -mid(kv[1])):
            self.guard.insert("", "end", values=(key, clock(mid(v)), clock(min(v)), clock(max(v)), len(v)))

    @staticmethod
    def _ends(j):
        """(from, to) of the route. Journeys from before this was kept go by the stops you worked."""
        names = [x["name"] for x in j["stops"] if x["name"] != "Unknown stop"]
        return (j.get("from") or (names[0] if names else ""),
                j.get("to") or (names[-1] if len(names) > 1 and j.get("ended") else ""))

    def _stops(self):
        self.stops.delete(*self.stops.get_children())
        pick = self.trips.selection()
        j = self.shown.get(pick[0]) if pick else None
        self.which.config(text=f"Stops on {j['train'] or 'this journey'}" if j else "No journeys yet. They appear here once you've worked a station.")
        n = passengers(j) if j else 0
        self.people.config(text=f"{n} passenger{'' if n == 1 else 's'} checked: {j['valid']} valid, {j['invalid']} invalid" + (
            f", {j['check']} it couldn't read" if j.get("check") else "") if j else "")
        for x in j["stops"] if j else ():
            self.stops.insert("", "end", values=(x["at"], x["name"], clock(x["run"]), clock(x["guarding"])))

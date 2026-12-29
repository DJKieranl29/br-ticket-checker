"""How the overlay looks: the small panel over the game, and the window behind its cog."""
import tkinter as tk
import webbrowser
from tkinter import ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

import checker as c
import debug
import icons
import system
import update
from paths import ASSETS
from version import VERSION

CLEAR = (1, 2, 3)
BG, EDGE, INK, SOFT, FAINT = (22, 24, 31), (58, 62, 76), (244, 246, 250), (176, 182, 196), (122, 128, 144)
#        accent colour, icon
LOOKS = {"VALID": ((52, 184, 104), "\ue73e"), "INVALID": ((186, 58, 66), "\ue711"), "CHECK": ((184, 128, 24), "\ue7ba"),
         "STOP": ((214, 40, 48), "\ue7ba"), "SOON": ((184, 128, 24), "\ue7ba"), "IDLE": ((96, 104, 128), "\ue7c0"), "BUSY": ((96, 104, 128), "\ue721")}
WIDTH = 372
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


def wrap(text, f, width):
    lines = [""]
    for word in text.split():
        trial = (lines[-1] + " " + word).strip()
        if lines[-1] and f.getlength(trial) > width:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def render(kind, title, lines, part=None, k=1.0, buttons=True, flag=None):
    """The panel as a picture, and where its two buttons are: {name: (l, t, r, b)}."""
    z = 2 * k                                       # drawn double size, then shrunk, for smooth edges
    accent, icon = LOOKS[kind]
    verdict = kind in ("VALID", "INVALID", "CHECK", "STOP")
    big, small = font("bold", (25 if verdict else 17) * z), font("text", 13.5 * z)
    room = (WIDTH - 72 - 16 - (0 if verdict or not buttons else 52)) * z
    heads = wrap(title, big, room)
    body = [w for l in lines if l for w in wrap(l, small, (WIDTH - 72 - 16) * z)][:5]
    hh, bh = (31 if verdict else 23) * z, 19 * z
    H = int(max(64 * z, 14 * z + hh * len(heads) + bh * len(body) + 14 * z) + (8 * z if part is not None else 0))
    W = int(WIDTH * z)
    img = Image.new("RGB", (W, H), CLEAR)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, W - 1, H - 1), 14 * z, fill=BG, outline=accent if verdict else EDGE, width=max(2, int(1.5 * z)))
    mid = (H - (8 * z if part is not None else 0)) / 2
    d.ellipse((16 * z, mid - 20 * z, 56 * z, mid + 20 * z), fill=accent)
    glyph(d, (36 * z, mid), icon, 19 * z, INK, accent)
    y = mid - (hh * len(heads) + bh * len(body)) / 2
    for line in heads:
        d.text((72 * z, y + hh / 2), line, font=big, fill=INK, anchor="lm")
        y += hh
    for line in body:
        d.text((72 * z, y + bh / 2), line, font=small, fill=SOFT, anchor="lm")
        y += bh
    if part is not None:
        l, r, t = 16 * z, W - 16 * z, H - 13 * z
        d.rounded_rectangle((l, t, r, t + 4 * z), 2 * z, fill=(48, 52, 64))
        if part > .01:
            d.rounded_rectangle((l, t, l + max(4 * z, (r - l) * min(1, part)), t + 4 * z), 2 * z, fill=accent)
    hot = {}
    if buttons and not verdict:
        for name, sign, x in (("settings", "\ue713", WIDTH - 46), ("close", "\ue711", WIDTH - 21)):
            glyph(d, (x * z, 19 * z), sign, 12 * z, FAINT, BG)
            hot[name] = tuple(int(v * k) for v in (x - 12, 6, x + 12, 32))
    if verdict and kind != "STOP" and flag is not None:     # mark this one as wrong
        ink = (255, 196, 64) if flag else FAINT
        glyph(d, ((WIDTH - 24) * z, 22 * z), "\ue7c1", 15 * z, ink, BG)
        d.text(((WIDTH - 38) * z, 22 * z), "Marked wrong" if flag else "Wrong?", font=font("text", 11.5 * z), fill=ink, anchor="rm")
        hot["flag"] = tuple(int(v * k) for v in (WIDTH - (130 if flag else 92), 6, WIDTH - 6, 40))
    small_img = img.resize((W // 2, H // 2), Image.LANCZOS)
    # see-through corners need the exact clear colour, not a blend with it
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), 14 * z, fill=255)
    mask = mask.resize(small_img.size, Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
    solid = Image.new("RGB", small_img.size, CLEAR)
    solid.paste(small_img, mask=mask)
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
    BG, CARD, INK, SOFT, HOT = "#14161c", "#1e212b", "#f4f6fa", "#a9b0c0", "#8a5cff"

    def __init__(self, root, settings, journeys, times, new_train, tickets=None, updates=None, table=None, finder=None):
        self.root, self.settings, self.journeys, self.times, self.new_train = root, settings, journeys, times, new_train
        self.tickets, self.seen, self.only_wrong = tickets, None, False
        self.updates, self.table, self.finder = updates, table, finder
        self.win = None

    def show(self):
        if self.win and self.win.winfo_exists():
            self.refresh()
            self.win.deiconify(); self.win.lift(); self.win.focus_force()
            return
        w = self.win = tk.Toplevel(self.root)
        w.withdraw()                                # until it is styled
        w.title("Ticket checker")
        w.configure(bg=self.BG)
        w.geometry("1040x810")
        w.minsize(940, 700)
        st = ttk.Style(w)
        st.theme_use("clam")
        st.configure("TNotebook", background=self.BG, borderwidth=0, tabmargins=(14, 12, 14, 0))
        st.configure("TNotebook.Tab", background=self.BG, foreground=self.SOFT, font=system.ui("semi", 11),
                     padding=(16, 8), borderwidth=0)
        st.map("TNotebook.Tab", background=[("selected", self.CARD)], foreground=[("selected", self.INK)])
        st.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"sticky": "nswe", "children": [("Notebook.label", {"sticky": ""})]})]})])
        for n, back in (("Treeview", self.CARD), ("Treeview.Heading", self.CARD)):
            st.configure(n, background=back, fieldbackground=back, foreground=self.INK, borderwidth=0,
                         relief="flat", font=system.ui("text", 10), rowheight=30)
        st.configure("Treeview.Heading", foreground=self.SOFT, font=system.ui("semi", 9), padding=(6, 6))
        st.map("Treeview.Heading", background=[("active", self.CARD)])
        st.map("Treeview", background=[("selected", "#39305c")], foreground=[("selected", self.INK)])
        st.configure("Vertical.TScrollbar", background="#343948", troughcolor=self.CARD, borderwidth=0, arrowcolor=self.SOFT)
        flat = dict(bordercolor=self.CARD, lightcolor=self.CARD, darkcolor=self.CARD)
        for n in ("Treeview", "Treeview.Heading", "Vertical.TScrollbar"):
            st.configure(n, **flat)
        for n in ("TNotebook", "TNotebook.Tab"):
            st.configure(n, bordercolor=self.BG, lightcolor=self.BG, darkcolor=self.BG)
        st.map("TNotebook.Tab", expand=[("selected", (0, 0, 0, 0))], padding=[("selected", (16, 8))],
               lightcolor=[("selected", self.CARD)], bordercolor=[("selected", self.CARD)])
        st.map("Vertical.TScrollbar", background=[("disabled", self.CARD), ("active", "#454b5e")],
               arrowcolor=[("disabled", self.CARD)])
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("TFrame", background=self.CARD)
        book = ttk.Notebook(w)
        book.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        w.update_idletasks()
        system.dark_bar(w)
        badge = Image.new("RGBA", (64, 64))
        d = ImageDraw.Draw(badge)
        d.ellipse((0, 0, 63, 63), fill=self.HOT)
        glyph(d, (32, 32), "\ue7c0", 36, "white", self.HOT)
        self.badge = ImageTk.PhotoImage(badge, master=w)
        w.iconphoto(False, self.badge)
        self.tabs = {n: ttk.Frame(book) for n in ("Tickets", "Journeys", "Timings", "Timetable", "Settings", "Credits")}
        for n, f in self.tabs.items():
            book.add(f, text=n)
        self.book = book
        self._tickets(self.tabs["Tickets"])
        self._journeys(self.tabs["Journeys"])
        self._timings(self.tabs["Timings"])
        self._timetable(self.tabs["Timetable"])
        self._settings(self.tabs["Settings"])
        self._credits(self.tabs["Credits"])
        book.bind("<<NotebookTabChanged>>", lambda e: self.refresh())
        self.refresh()
        w.deiconify()
        w.after(1500, self._watch)

    def _table(self, parent, cols, height=8):
        f = ttk.Frame(parent)
        t = ttk.Treeview(f, columns=[c for c, _, _ in cols], show="headings", height=height, selectmode="browse")
        for c, width, side in cols:
            t.heading(c, text=c, anchor=side)
            t.column(c, width=width, anchor=side, stretch=True)
        bar = ttk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        return f, t

    def _head(self, parent, text):
        l = tk.Label(parent, text=text, bg=self.CARD, fg=self.INK, font=system.ui("semi", 12), anchor="w")
        l.pack(fill="x", padx=18, pady=(16, 4))
        return l

    def _tickets(self, f):
        top = tk.Frame(f, bg=self.CARD)
        top.pack(fill="x", padx=18, pady=(14, 4))
        self.count = tk.Label(top, bg=self.CARD, fg=self.INK, font=system.ui("semi", 12), anchor="w")
        self.count.pack(side="left")
        self.filter = tk.Label(top, font=system.ui("semi", 9), padx=12, pady=4, cursor="hand2")
        self.filter.pack(side="right")

        def flip(e):
            self.only_wrong = not self.only_wrong
            self._fill_tickets()
        self.filter.bind("<Button-1>", flip)
        low = tk.Frame(f, bg=self.CARD)
        low.pack(side="bottom", fill="x", padx=18, pady=14)
        box, self.list = self._table(f, (("Time", 80, "w"), ("From", 130, "w"), ("To", 130, "w"), ("Ticket", 155, "w"),
                                         ("Result", 70, "w"), ("Why", 245, "w"), ("Marked", 150, "w")), 8)
        box.pack(fill="both", expand=True, padx=14)
        self.list.tag_configure("INVALID", foreground="#ff8a8f")
        self.list.tag_configure("VALID", foreground="#7fe0a3")
        self.list.tag_configure("CHECK", foreground="#ffc861")
        self.list.bind("<<TreeviewSelect>>", lambda e: self._ticket())
        # the picture, beside what was read and how to mark it
        self.shot = tk.Label(low, bg="#14161c", cursor="hand2", bd=0)
        self.shot.pack(side="left")
        self.shot.bind("<Button-1>", lambda e: self._open())
        side = tk.Frame(low, bg=self.CARD)
        side.pack(side="left", fill="both", expand=True, padx=(16, 0))
        self.about = tk.Label(side, bg=self.CARD, fg=self.SOFT, font=system.ui("text", 9), justify="left", anchor="nw", wraplength=420)
        self.about.pack(fill="x")
        row = tk.Frame(side, bg=self.CARD)
        row.pack(side="bottom", fill="x")
        self.note = tk.Entry(row, bg="#14161c", fg=self.INK, insertbackground=self.INK, relief="flat", font=system.ui("text", 10))
        self.note.pack(fill="x", ipady=6)
        for ev in ("<Return>", "<FocusOut>"):
            self.note.bind(ev, lambda e: self._note())
        tk.Label(side, text="What did it get wrong? (saves by itself)", bg=self.CARD, fg=self.SOFT,
                 font=system.ui("text", 9), anchor="w").pack(side="bottom", fill="x", pady=(8, 2))
        marks = tk.Frame(side, bg=self.CARD)
        marks.pack(side="bottom", fill="x", pady=(8, 0))
        self.marks = {}
        for text in ("It was right", *(self.tickets.WRONG if self.tickets else ())):
            b = tk.Label(marks, text=text, font=system.ui("semi", 9), padx=9, pady=4, cursor="hand2")
            b.pack(side="left", padx=(0, 5))
            b.bind("<Button-1>", lambda e, v="" if text == "It was right" else text: self._mark(v))
            self.marks["" if text == "It was right" else text] = b
        self.picked = None

    def _fill_tickets(self):
        if not self.tickets:
            return
        with self.tickets.lock:
            every = [dict(t) for t in reversed(self.tickets.all)]
            self.seen = self.tickets.version
        wrong = [t for t in every if t["wrong"] or t.get("game")]
        told = sum(bool(t.get("game")) for t in every)
        self.count.config(text=f"{len(every)} tickets, {sum(bool(t['wrong']) for t in every)} marked wrong"
                          + (f", {told} told off by the game" if told else ""))
        self.filter.config(text="Only mistakes", bg=self.HOT if self.only_wrong else "#343948",
                           fg="white" if self.only_wrong else self.SOFT)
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
            b.config(bg=self.HOT if on else "#343948", fg="white" if on else self.SOFT)
        if changed or t is None:
            self.note.delete(0, "end")
            self.note.insert(0, t["note"] if t else "")
        pic = Image.new("RGB", (400, 225), "#14161c")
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
        self.score = self._head(f, "Past journeys")
        box, self.trips = self._table(f, (("When", 115, "w"), ("Train", 130, "w"), ("From", 145, "w"), ("To", 145, "w"),
                                          ("Stops", 50, "e"), ("Avg run", 65, "e"), ("Avg guarding", 95, "e"),
                                          ("Valid", 50, "e"), ("Invalid", 55, "e"), ("Points", 60, "e")), 7)
        box.pack(fill="both", expand=True, padx=14)
        self.which = self._head(f, "Stops")
        box, self.stops = self._table(f, (("Arrived", 80, "w"), ("Station", 260, "w"),
                                          ("Run to here", 110, "e"), ("Guarding", 110, "e")), 7)
        box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.trips.bind("<<TreeviewSelect>>", lambda e: self._stops())

    def _timings(self, f):
        self._head(f, "Runs between stations, longest first")
        box, self.runs = self._table(f, (("From", 220, "w"), ("To", 220, "w"), ("Usual time", 90, "e"),
                                         ("Fastest", 80, "e"), ("Slowest", 80, "e"), ("Timed", 60, "e")), 8)
        box.pack(fill="both", expand=True, padx=14)
        self._head(f, "Guarding at each station")
        box, self.guard = self._table(f, (("Station", 300, "w"), ("Usual time", 90, "e"), ("Fastest", 80, "e"),
                                          ("Slowest", 80, "e"), ("Timed", 60, "e")), 6)
        box.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def _button(self, parent, text, do, hot=False):
        b = tk.Label(parent, text=text, bg=self.HOT if hot else "#343948", fg="white", font=system.ui("semi", 10),
                     padx=14, pady=6, cursor="hand2")
        b.bind("<Button-1>", lambda e: do())
        return b

    def _timetable(self, f):
        """Is it reading the timetable, and what to do if not."""
        def text(s):
            l = tk.Label(f, text=s, bg=self.CARD, fg=self.SOFT, font=system.ui("text", 10), anchor="w", justify="left", wraplength=900)
            l.pack(fill="x", padx=18, pady=(0, 8))
            return l
        self._head(f, "Trouble reading the timetable?")
        text("This shows a box over the game where it thinks the timetable is, and what it reads on each row. If the box is in the "
             "wrong place, press Find it. If that doesn't work, drag the bar to move the box and the purple corner to resize it, "
             "until its left, right and bottom edges match the timetable's.")
        r = tk.Frame(f, bg=self.CARD)
        r.pack(fill="x", padx=18, pady=(0, 6))

        def go():
            self.finder.show(not self.finder.on)
            if self.finder.on:
                self.win.iconify()                      # out of the way of the game
        self.debug = self._button(r, "", go, True)
        self.debug.pack(side="left")
        self.state = tk.Label(r, bg=self.CARD, fg=self.INK, font=system.ui("text", 10), anchor="w")
        self.state.pack(side="left", padx=14)
        self._head(f, "Stops it has read")
        text("Is a station's name wrong? Click it, type the right name and press Save. It will know that station from then on.")
        low = tk.Frame(f, bg=self.CARD)
        low.pack(side="bottom", fill="x", padx=18, pady=14)
        box, self.calls = self._table(f, (("Time", 80, "w"), ("Station", 300, "w"), ("Also read as", 400, "w")), 9)
        box.pack(fill="both", expand=True, padx=14)
        self.right = tk.Entry(low, bg="#14161c", fg=self.INK, insertbackground=self.INK, relief="flat", font=system.ui("text", 11), width=34)
        self.right.pack(side="left", ipady=6)
        self._button(low, "Save", self._rename, True).pack(side="left", padx=8)
        self._button(low, "Forget all corrections", lambda: self._names({})).pack(side="right")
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
        self.table.reset.set()                          # read it again with the right names

    def _credits(self, f):
        mid = tk.Frame(f, bg=self.CARD)
        mid.place(relx=.5, rely=.46, anchor="center")
        logo = Image.open(ASSETS / "logo.png").convert("RGBA")
        logo.thumbnail((220, 220), Image.LANCZOS)
        self.logo = ImageTk.PhotoImage(logo, master=self.win)
        tk.Label(mid, image=self.logo, bg=self.CARD, bd=0).pack(pady=(0, 18))
        tk.Label(mid, text="Made by Kieranl29 Productions", bg=self.CARD, fg=self.INK, font=system.ui("semi", 18)).pack()
        tk.Label(mid, text=f"Ticket checker {VERSION}", bg=self.CARD, fg=self.SOFT, font=system.ui("text", 10)).pack(pady=(4, 16))
        self._button(mid, "kl29.co.uk", lambda: webbrowser.open("https://kl29.co.uk"), True).pack()

    def _settings(self, f):
        s = self.settings

        def row(text):
            r = tk.Frame(f, bg=self.CARD)
            r.pack(fill="x", padx=18, pady=3)
            tk.Label(r, text=text, bg=self.CARD, fg=self.INK, font=system.ui("text", 10), anchor="w").pack(side="left")
            return r

        def switch(key, text):
            b = tk.Label(row(text), width=6, font=system.ui("semi", 9), pady=4, cursor="hand2")

            def paint():
                b.config(text="On" if s[key] else "Off", bg=self.HOT if s[key] else "#343948",
                         fg="white" if s[key] else self.SOFT)
            b.bind("<Button-1>", lambda e: (s.set(key, not s[key]), paint()))
            b.pack(side="right")
            paint()

        def choice(key, text, options, say=str):
            r, made = row(text), []

            def paint():
                for v, b in made:
                    b.config(bg=self.HOT if s[key] == v else "#343948", fg="white" if s[key] == v else self.SOFT)
            for v in reversed(options):
                b = tk.Label(r, text=say(v), font=system.ui("semi", 9), padx=10, pady=4, cursor="hand2")
                b.bind("<Button-1>", lambda e, v=v: (s.set(key, v), paint()))
                b.pack(side="right", padx=(4, 0))
                made.append((v, b))
            paint()

        self._head(f, "Sounds")
        switch("sound_valid", "Beep when a ticket is valid")
        switch("sound_invalid", "Beep when a ticket is invalid")
        self._head(f, "Showing what's wrong")
        switch("boxes", "Boxes around what's wrong")
        switch("arrow", "Arrow from the cursor to the box")
        switch("pulse", "Pulse when a box appears")
        choice("colour", "Box and arrow colour", list(s.COLOURS))
        switch("keys", "Keys: E to accept, reject or kick, Q to cancel")
        switch("hint", "Remind me of the keys if I'm on a ticket for a while")
        self._head(f, "Panel and journey")
        choice("place", "Panel position", s.PLACES)
        switch("advice", "Say when to check tickets")
        switch("guard", "Stop me checking tickets while guarding")
        switch("sound_alarm", "Alarm sound if I try")
        choice("back", "Be back at the doors this long before arriving", s.BACK, lambda v: f"{v}s")
        b = tk.Label(row("Changed to a different service?"), text="New train", font=system.ui("semi", 9),
                     bg="#343948", fg=self.INK, padx=12, pady=4, cursor="hand2")
        b.bind("<Button-1>", lambda e: (self.new_train(), b.config(text="Done"), b.after(1200, lambda: b.config(text="New train"))))
        b.pack(side="right")
        if not self.updates:
            return
        self._head(f, "Updates")
        auto = self.updates.updater.auto
        switch("updates", "Update by itself, when it starts or once Roblox is closed" if auto else "Look for updates")
        r = row("")
        say, go = r.winfo_children()[0], tk.Label(r, font=system.ui("semi", 9), padx=12, pady=4, cursor="hand2")
        go.pack(side="right")
        go.bind("<Button-1>", lambda e: self.updates.asked.set() if not self.updates.ready
                else self.updates.restart() if auto else webbrowser.open(update.PAGE))

        def paint():
            up = self.updates
            say.config(text=f"Version {up.version or '...'}" + (f". {up.said}" if up.said else ""), fg=self.SOFT)
            go.config(text=("Update now" if auto else "Download") if up.ready else "Check now", bg=self.HOT if up.ready else "#343948", fg="white" if up.ready else self.INK)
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
        self.score.config(text="Past journeys" + (
            f"   \u2022   {now:,} points, {earned:,} earned since you opened this" if now is not None else ""))
        keep = self.trips.selection()
        self.shown = {str(i): j for i, j in every}
        self.trips.delete(*self.trips.get_children())
        for i, j in every:
            when = f"{j['started'][8:10]}/{j['started'][5:7]} at {j['started'][11:16]}"
            self.trips.insert("", "end", iid=str(i), values=(
                when, j["train"] or "Unknown", *self._ends(j), len(j["stops"]), mean([x["run"] for x in j["stops"] if x["run"]]),
                mean([x["guarding"] for x in j["stops"] if x["guarding"]]), j["valid"], j["invalid"],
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
        for x in j["stops"] if j else ():
            self.stops.insert("", "end", values=(x["at"], x["name"], clock(x["run"]), clock(x["guarding"])))

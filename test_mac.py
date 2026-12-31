"""Runs the whole checker on a Mac over a pretend game window. Run: python test_mac.py folder-for-pictures"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path


def game(folder):
    """The pretend game: shows whichever screen it's told to, and writes down where it's clicked."""
    import tkinter as tk

    from PIL import Image, ImageTk

    from pretend import screen
    root = tk.Tk()
    root.title("Pretend game")
    W = root.winfo_screenwidth()
    H = min(W * 9 // 16, root.winfo_screenheight() - 65)
    W = H * 16 // 9
    root.geometry(f"{W}x{H}+0+25")
    face = tk.Label(root, bd=0, highlightthickness=0)
    face.pack()
    now = [None]

    def tick():
        try:
            want = (folder / "scene").read_text()
        except OSError:
            want = ""
        if want and want != now[0]:
            now[0] = want
            root.pic = ImageTk.PhotoImage(screen(**json.loads(want)).resize((W, H), Image.LANCZOS))
            face.config(image=root.pic)
            (folder / "size").write_text(json.dumps([W, H]))
        root.after(50, tick)
    face.bind("<Button-1>", lambda e: (folder / "click").write_text(json.dumps([e.x * 1920 / W, e.y * 1080 / H])))
    root.lift()
    root.focus_force()
    tick()
    root.mainloop()


if len(sys.argv) > 2 and sys.argv[1] == "--game":
    game(Path(sys.argv[2]))
    sys.exit()

tmp = Path(tempfile.mkdtemp())
os.environ["BR_DATA"] = str(tmp)
shots = Path(sys.argv[1] if len(sys.argv) > 1 else tmp)
shots.mkdir(exist_ok=True)

import Quartz as CG

import checker as c
import debug
import keys
import mac
import notice
import overlay
import panel
import tutorial

bad, windows, tables = 0, [], []


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more), flush=True)


def wait(test, most=12):
    end = time.monotonic() + most
    while time.monotonic() < end:
        try:
            if test():
                return True
        except Exception:
            pass
        time.sleep(.1)
    return False


def scene(**k):
    (tmp / "scene.new").write_text(json.dumps(k))
    (tmp / "scene.new").replace(tmp / "scene")


def shoot(name):
    subprocess.run(["screencapture", "-x", str(shots / f"{name}.png")])


def debug_said(table):
    return debug.verdict(table)


def drive():
    try:
        ok("allowed to see the screen", not mac.problem(), mac.problem())
        ok("finds the game", wait(lambda: mac.roblox_box()), mac._windows()[:12])
        box = mac.roblox_box()
        print("    display", CG.CGDisplayBounds(CG.CGMainDisplayID()).size, "game", box, "scale", mac.scale(), "size", (tmp / "size").read_text())
        W, H = json.loads((tmp / "size").read_text())
        ok("the game without its title bar", box and abs((box[2] - box[0]) / mac.scale() - W) < 3 and abs((box[3] - box[1]) / mac.scale() - H) < 3, box, W, H)
        t0 = time.perf_counter()
        g = mac.Grabber()
        for _ in range(10):
            pic = g(box)
        print(f"    a full picture takes {(time.perf_counter() - t0) * 100:.0f} ms")
        pic.save(shots / "grab.png")
        mac._windows()
        table = tables[0]
        ok("asks guard or driver", wait(lambda: choices and choices[0].win, 20))
        overlay_root[0].after(0, lambda: choices[0].pick("Driver"))
        up = lambda: [w for w in mac._windows() if w[0] == os.getpid() and w[3] == 1000 and w[4][0] > 0]
        ok("driver: only the small button", wait(lambda: len(up()) == 1 and up()[0][4][2] < 120, 15), up())
        overlay_root[0].after(0, lambda: choices[0].pick("Guard"))
        ok("guard: the panel", wait(lambda: len(up()) == 1 and up()[0][4][2] > 200, 15), up())
        # the pretend game shrinks to fit its window. The real one doesn't, so it isn't worked out here
        table._size, c.ui = lambda *a: False, 1.0
        table.resized += 1
        if H < 900:                                         # a small display: too small for the pretend game's writing
            time.sleep(3)
            shoot("1-ready")
            overlay_root[0].after(0, windows[0].show)
            ok("the window opens", wait(lambda: windows[0].win and windows[0].win.winfo_viewable()))
            time.sleep(1.5)
            shoot("5-window")
            ok("no errors", "Traceback" not in (tmp / "log.txt").read_text(), (tmp / "log.txt").read_text()[-3000:])
            print("failed:", bad, "(small display, so only the windows were tested)", flush=True)
            child.kill()
            os._exit(1 if bad else 0)
        ok("reads the timetable", wait(lambda: table.now.complete, 40), table.now.ordered())
        time.sleep(1)
        shoot("1-ready")

        def panel_shows():
            """The panel's picture is really on the screen: its card is lighter than nothing and has white writing."""
            subprocess.run(["screencapture", "-x", str(tmp / "p.png")])
            from PIL import Image
            im = Image.open(tmp / "p.png").convert("L")
            n = im.width / CG.CGDisplayBounds(CG.CGMainDisplayID()).size.width
            w = next(w[4] for w in mac._windows() if w[0] == os.getpid() and w[3] == 1000 and w[4][0] > 0 and w[4][2] > 100)
            part = im.crop([int(v * n) for v in (w[0], w[1], w[0] + w[2], w[1] + w[3])])
            return sum(part.histogram()[200:]) > 60
        ok("the panel shows", wait(panel_shows, 6), mac._windows()[:12])

        def last():
            return table.tickets.all[-1]
        scene(dest=["BGN", "BELMOND GREEN"])
        ok("valid ticket", wait(lambda: last()["verdict"] == "VALID", 30), table.tickets.all[-1:])
        time.sleep(.5)
        shoot("2-valid")
        scene(ticket=False)
        time.sleep(1.5)
        scene()
        ok("invalid ticket", wait(lambda: last()["verdict"] == "INVALID" and last()["why"][0].startswith("To"), 30), table.tickets.all[-1:])
        time.sleep(2.2)
        shoot("3-invalid")
        ok("something to point at", len(table.marks) == 1, table.marks)
        ok("E is held back on it", table.invalid)

        # the real mouse, and the real button
        press = keys.Keys(threading.Event(), mac.Grabber, mac.roblox_box, lambda: True, lambda: True, print)
        (tmp / "click").unlink(missing_ok=True)
        got = press.press(mac.Grabber(), keys.Q)
        hit = wait(lambda: (tmp / "click").exists(), 3) and json.loads((tmp / "click").read_text())
        ok("Q clicks Cancel", got and hit and 834 < hit[0] < 930 and 1039 < hit[1] < 1073, got, hit)
        m, through = mac.Mouse(), []
        time.sleep(.6)                                      # Q puts the mouse back where it was
        for i in range(6):
            (tmp / "click").unlink(missing_ok=True)
            x0, y0, x1, y1 = table.marks[0]
            x, y = x0 + (x1 - x0) * (i + 1) / 7, (y0 + y1) / 2
            m.move(x, y)
            time.sleep(.15)
            m.button(True); time.sleep(.05); m.button(False)
            hit = wait(lambda: (tmp / "click").exists(), 1.5) and json.loads((tmp / "click").read_text())
            at = ((x - box[0]) * 1920 / (box[2] - box[0]), (y - box[1]) * 1080 / (box[3] - box[1]))
            through.append(bool(hit) and abs(hit[0] - at[0]) + abs(hit[1] - at[1]) < 12)
            if not through[-1]:
                print("    scan missed", at, hit, m.pos(), [w for w in mac._windows() if w[4][0] <= x / mac.scale() <= w[4][0] + w[4][2]
                                                  and w[4][1] <= y / mac.scale() <= w[4][1] + w[4][3]][:6])
            time.sleep(.6)                                  # or it counts as a double click
        ok("clicks go through the boxes", all(through), through)
        mac.CG.CGEventPost(CG.kCGHIDEventTap, CG.CGEventCreateKeyboardEvent(None, mac.E, True))
        down = wait(lambda: mac.held(mac.E), 2)
        mac.CG.CGEventPost(CG.kCGHIDEventTap, CG.CGEventCreateKeyboardEvent(None, mac.E, False))
        ok("notices the E key", down and wait(lambda: not mac.held(mac.E), 2))
        ok("the game is in front", mac.in_front(), mac._windows()[:6])

        scene(ticket=False, message="Close Doors")
        ok("guarding", wait(lambda: table.watch.blocking), table.watch.guarding)
        scene(message="Close Doors")
        ok("ticket while guarding sets off the alarm", wait(lambda: table.alarm))
        time.sleep(1)
        shoot("4-alarm")
        ok("our own windows stay out of the picture", c.ticket_prompt(mac.Grabber()(mac.roblox_box())))
        scene(ticket=False)
        ok("and it stops", wait(lambda: table.alarm is None))
        overlay_root[0].after(0, windows[0].show)
        ok("the window opens", wait(lambda: windows[0].win and windows[0].win.winfo_viewable()))
        time.sleep(1.5)
        shoot("5-window")
        overlay_root[0].after(0, lambda: windows[0].book.select(windows[0].tabs["Settings"]))
        time.sleep(1)
        shoot("6-settings")
        overlay_root[0].after(0, lambda: windows[0].book.select(windows[0].tabs["Debug"]))
        time.sleep(1)
        shoot("7-timetable")
        overlay_root[0].after(0, lambda: windows[0].book.select(windows[0].tabs["Tutorials"]))
        time.sleep(1)
        shoot("7-tutorials")
        big = lambda: [w for w in mac._windows() if w[0] == os.getpid() and w[3] == 1000 and w[4][0] > 0 and w[4][2] > 300 and w[4][3] > 300]
        for i, mode in enumerate(("Guard", "Driver", "How to guard", tutorial.MOVED_)):
            overlay_root[0].after(0, lambda mode=mode: windows[0].teach(mode))
            ok(f"the {mode} tutorial", wait(big, 6), mac._windows()[:9])
            overlay_root[0].after(0, lambda: lessons[0].h[1].setSharingType_(1))       # or it's left out of the picture
            time.sleep(1)
            shoot(f"7-tutorial-{i}")
        overlay_root[0].after(0, lessons[0].close)
        ok("closes again", wait(lambda: not big(), 6))
        # the timetable debugger: drag the box away with the real mouse, then have it find its own way back
        finder = windows[0].finder
        overlay_root[0].after(0, lambda: (windows[0].win.withdraw(), finder.show()))
        ok("the debugger shows", wait(lambda: finder.last and finder.last[4], 15), finder.last)
        time.sleep(1)
        shoot("8-debugger")
        n = mac.scale()
        bar = finder.wins["bar"][0]
        x, y = (bar.winfo_x() + 60) * n, (bar.winfo_y() + 55) * n
        m.move(x, y); time.sleep(.2); m.button(True); time.sleep(.1)
        for i in range(1, 6):
            mac.CG.CGEventPost(CG.kCGHIDEventTap, CG.CGEventCreateMouseEvent(None, CG.kCGEventLeftMouseDragged, (x / n + 30 * i, y / n - 10 * i), 0))
            time.sleep(.1)
        m.button(False)
        ok("dragging moves the box", wait(lambda: overlay.settings["table"], 4), overlay.settings["table"])
        ok("and then it can't read", wait(lambda: not table.now.complete, 8))
        shoot("9-moved")
        overlay_root[0].after(0, finder.find)
        ok("it finds the timetable again", wait(lambda: table.now.complete, 40), overlay.settings["table"], debug_said(table))
        shoot("10-found")
        # draw round the points with the real mouse
        overlay_root[0].after(0, lambda: finder.pick("points"))
        ok("reads another part", wait(lambda: finder.look, 15), finder.look)
        overlay_root[0].after(0, finder.draw)
        time.sleep(1)
        shoot("11-drawing")
        box = mac.roblox_box()
        k = (box[3] - box[1]) / 1080
        a, b = [((box[0] + x * k) / n, (box[1] + y * k) / n) for x, y in ((1500, 12), (1602, 56))]
        m.move(a[0] * n, a[1] * n); time.sleep(.2); m.button(True); time.sleep(.1)
        for i in range(1, 6):
            at = a[0] + (b[0] - a[0]) * i / 5, a[1] + (b[1] - a[1]) * i / 5
            mac.CG.CGEventPost(CG.kCGHIDEventTap, CG.CGEventCreateMouseEvent(None, CG.kCGEventLeftMouseDragged, at, 0))
            time.sleep(.1)
        m.button(False)
        # there are no points in the pretend game, so it has to say so and change nothing
        ok("a drawn box is tried", wait(lambda: finder.news and finder.news[:2] == debug.LOST, 15), finder.news)
        ok("and not kept if it can't be read", "points" not in overlay.settings["areas"], overlay.settings["areas"])
        time.sleep(2)
        shoot("12-drawn")
        log = (tmp / "log.txt").read_text()
        ok("no errors", "Traceback" not in log, log[-3000:])
        print(log[:1500])
    except Exception:
        import traceback
        ok("finished", False, traceback.format_exc())
    print("failed:", bad, flush=True)
    child.kill()
    os._exit(1 if bad else 0)


def bigger():
    """Some of GitHub's Macs start with a tiny display."""
    d = CG.CGMainDisplayID()
    modes = [(CG.CGDisplayModeGetWidth(m), CG.CGDisplayModeGetHeight(m), CG.CGDisplayModeGetPixelWidth(m), m)
             for m in CG.CGDisplayCopyAllDisplayModes(d, {CG.kCGDisplayShowDuplicateLowResolutionModes: True}) or ()]
    print("    display modes", sorted({m[:3] for m in modes}), flush=True)
    best = [m for m in modes if 1080 <= m[1] <= 1300 and m[0] >= 1900]
    if CG.CGDisplayBounds(d).size.height < 1000 and best:
        print("    display changed", CG.CGDisplaySetDisplayMode(d, max(best, key=lambda m: m[2])[3], None), flush=True)
        time.sleep(3)


bigger()
overlay_root, choices, lessons = [], [], []
make, make_table = panel.Window, overlay.Timetable


def keep_window(root, *a):
    overlay_root.append(root)
    windows.append(make(root, *a))
    return windows[0]


class Kept(notice.Choose):
    def __init__(self, *a):
        super().__init__(*a)
        choices.append(self)


class Taught(tutorial.Tutorial):
    def __init__(self, *a):
        super().__init__(*a)
        lessons.append(self)


def keep_table(*a):
    tables.append(make_table(*a))
    return tables[0]


panel.Window, overlay.Timetable, notice.Choose, tutorial.Tutorial = keep_window, keep_table, Kept, Taught
mac.APPS = ("Python", "python", "python3", "python3.13")
overlay.settings.data.update(taught_guard=True, taught_driver=True)     # opened near the end instead
scene(ticket=False)
child = subprocess.Popen([sys.executable, __file__, "--game", str(tmp)])
threading.Timer(330, lambda: (print("FAIL took too long", flush=True), child.kill(), os._exit(1))).start()
threading.Thread(target=drive, daemon=True).start()
overlay.main()

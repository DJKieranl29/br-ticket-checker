"""Tests for shortcuts, and for staying on top of other programs. Run: .venv\\Scripts\\python test_shortcut.py"""
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

import shortcut
import system

native = __import__("mac" if system.MAC else "win")

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


if "--rival" in sys.argv:                           # another always-on-top program, that keeps getting in front
    r = tk.Tk()
    r.overrideredirect(True)
    r.geometry("200x120+60+60")
    r.attributes("-topmost", True)
    r.update()
    print("up", flush=True)
    r.after(6000, r.destroy)
    r.mainloop()
    sys.exit()

folder = Path(tempfile.mkdtemp())
if not system.MAC:
    target = folder / "caf\u00e9 checker.exe"
    target.write_bytes(b"")
    shortcut.link(folder / "a.lnk", target)
    ok("makes a shortcut", (folder / "a.lnk").read_bytes()[:4] == b"L\0\0\0")
    ok("to the right thing", target.name.encode("utf-16-le") in (folder / "a.lnk").read_bytes())
    shortcut.link(folder / "a.lnk", target)
    ok("and again over the top", len(list(folder.glob("*.lnk"))) == 1)
    ok("finds the desktop and Start menu", all(shortcut.folder(f).is_dir() for f in (shortcut.DESKTOP, shortcut.PROGRAMS)))
    shortcut.program = lambda: target
    ok("none needed if it's kept there", shortcut._make(folder) == target)
    try:
        shortcut.link(folder / "nowhere" / "a.lnk", target)
        ok("says if it can't", False)
    except OSError:
        ok("says if it can't", True)
ok("knows what to open", shortcut.program().exists(), shortcut.program())

root = tk.Tk()
root.withdraw()
handles = []
for i in range(2):
    w = tk.Toplevel(root, bg="red")
    w.overrideredirect(True)
    w.geometry("10x10+-9000+-9000")
    handles.append(system.float_window(w))
    system.place(handles[-1], 70 + i * 10, 70 + i * 10, 80, 50)


def order():
    """Which is where, front to back: 0 and 1 are ours, r is the rival."""
    root.update()
    if system.MAC:
        ids = {int(h[1].windowNumber()): str(i) for i, h in enumerate(handles)}
        return "".join(ids.get(w[2]) or ("r" if w[0] == rival.pid else "") for w in native._windows())
    from ctypes import byref, wintypes
    out, h, pid = "", native.u.GetTopWindow(None), wintypes.DWORD()
    while h:
        native.u.GetWindowThreadProcessId(h, byref(pid))
        out += str(handles.index(h)) if h in handles else "r" if native.u.IsWindowVisible(h) and pid.value in family else ""
        h = native.u.GetWindow(h, 2)
    return out


rival = subprocess.Popen([sys.executable, __file__, "--rival"], stdout=subprocess.PIPE, text=True)
rival.stdout.readline()
family = {rival.pid}
if not system.MAC:       # in a virtual environment the real one is a child of it
    said = subprocess.run(["powershell", "-NoProfile", "-c", f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={rival.pid}').ProcessId"],
                          capture_output=True, text=True).stdout.split()
    family |= {int(n) for n in said}
time.sleep(.3)
print("    before", order())
system.keep_on_top()
got = order()
ok("back above another always-on-top program", got == "10r", got)
t = time.perf_counter()
for _ in range(20):
    system.keep_on_top()
print(f"    looking takes {(time.perf_counter() - t) * 50:.2f} ms")
ok("and leaves the order alone", order() == got, order())
rival.wait()
root.destroy()
print("failed:", bad)

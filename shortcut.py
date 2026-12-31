"""Shortcuts to the checker: one on the desktop, and help with pinning it to the taskbar (or the Dock on a Mac).

Neither Windows nor macOS lets a program pin itself, so for that it opens the right folder and you do the last bit.
"""
import ctypes
import os
import subprocess
import sys
import uuid
from pathlib import Path

from paths import EXE

HERE = Path(__file__).resolve().parent

MAC = sys.platform == "darwin"
NAME = "Ticket checker"
DESKTOP, PROGRAMS = "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "A77F5D77-2E2B-44C3-A6A2-ABA601054A51"
STEPS = ("Drag Ticket checker from the folder that's just opened onto your Dock." if MAC else
         "In the folder that's just opened, right-click Ticket checker and press Pin to taskbar. "
         "On Windows 11 it can be under Show more options.")


def program():
    """What a shortcut should open."""
    if EXE:
        return Path(sys.executable).parents[2] if MAC else Path(sys.executable)
    return HERE / "start.bat"


def can():
    """False where a shortcut wouldn't last: a Mac app still where it was downloaded is run from a hidden copy."""
    return EXE and "AppTranslocation" not in str(program()) if MAC else True


def _guid(text):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def folder(which):
    """One of Windows' own folders, wherever it's been moved to."""
    out = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(_guid(which)), 0, None, ctypes.byref(out)):
        raise OSError("can't find the folder")
    path = Path(out.value)
    ctypes.windll.ole32.CoTaskMemFree(out)
    return path


def link(path, target, icon=None):
    """Make a Windows shortcut, or point an old one at the right place."""
    def call(thing, n, types, *args):
        """Function n of a Windows object."""
        table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        if (code := ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[n])(thing, *args)) < 0:
            raise OSError(f"couldn't make the shortcut ({code & 0xffffffff:#x})")
    ole, P, S = ctypes.windll.ole32, ctypes.c_void_p, ctypes.c_wchar_p
    ole.CoInitialize(None)                              # does nothing if that's been done
    made, file = P(), P()
    if ole.CoCreateInstance(ctypes.byref(_guid("00021401-0000-0000-C000-000000000046")), None, 1,
                            ctypes.byref(_guid("000214F9-0000-0000-C000-000000000046")), ctypes.byref(made)) < 0:
        raise OSError("couldn't make the shortcut")
    try:
        call(made, 20, (S,), str(target))               # SetPath
        call(made, 9, (S,), str(Path(target).parent))   # SetWorkingDirectory
        call(made, 7, (S,), "Checks tickets in British Railway")
        call(made, 17, (S, ctypes.c_int), str(icon or target), 0)
        call(made, 0, (P, P), ctypes.byref(_guid("0000010B-0000-0000-C000-000000000046")), ctypes.byref(file))
        try:
            call(file, 6, (S, ctypes.c_int), str(path), 1)      # Save
        finally:
            call(file, 2, ())                           # let go of it
    finally:
        call(made, 2, ())


def _make(where):
    target = program()
    if target.parent == where:                          # it's kept there already
        return target
    path = where / f"{NAME}.lnk"
    link(path, target, None if EXE else HERE / "icon.ico")
    return path


def desktop():
    """Put one on the desktop. Returns where it is."""
    if not MAC:
        return _make(folder(DESKTOP))
    target, path = program(), Path.home() / "Desktop" / NAME
    if target.parent == path.parent:
        return target
    if path.is_symlink():
        path.unlink()
    path.symlink_to(target)
    return path


def pin():
    """Open the folder with the checker picked out, ready to pin. On Windows that also adds it to the Start menu."""
    if MAC:
        subprocess.Popen(["open", "-R", str(program())])
    else:
        subprocess.Popen(f'"{os.environ["WINDIR"]}\\explorer.exe" /select,"{_make(folder(PROGRAMS))}"')

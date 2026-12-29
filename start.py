"""Starts the checker, updating it first."""
import ctypes
import sys
import time

import update
from paths import EXE


def selftest():
    """Exit code 0 if this copy works, 3 if only Windows' text reader is missing. Used before switching to an update."""
    import tkinter

    from PIL import Image, ImageDraw, ImageFont

    import checker as c
    import overlay
    import panel
    from paths import ASSETS
    tkinter.Tcl()
    panel.render("INVALID", "INVALID", ["Date: test"], None, 1.0)
    if not all((ASSETS / f).exists() for f in ("valid.wav", "invalid.wav", "alarm.wav")) or not overlay.main:
        return 1
    if c.OcrEngine.try_create_from_user_profile_languages() is None:
        return 3
    im = Image.new("L", (300, 60), 255)
    ImageDraw.Draw(im).text((20, 15), "Off-Peak Return", font=ImageFont.truetype("arial.ttf", 26), fill=0)
    return 0 if c.same(" ".join(l[2] for l in c.ocr(im)), "Off-Peak Return", 80) else 1


def alone(wait):
    """False if the checker is already open. After an update the last one may still be closing."""
    k = ctypes.windll.kernel32
    end = time.monotonic() + wait
    while True:
        h = k.CreateMutexW(None, False, "BRTicketChecker")
        if k.GetLastError() != 183:
            return True                                 # kept until this program ends
        k.CloseHandle(ctypes.c_void_p(h))
        if time.monotonic() > end:
            return False
        time.sleep(.3)


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    restarted = "--update" in sys.argv
    update.say("Starting...")
    # a second copy would press the buttons twice
    if not alone(15 if restarted or "--updated" in sys.argv else 0):
        update.say()
        ctypes.windll.user32.MessageBoxW(None, "The ticket checker is already open.", "Ticket checker", 0x40)
        return
    if "--updated" not in sys.argv and (update.setting() or restarted):
        up = update.updates()
        try:
            if up.apply() and EXE:
                update.relaunch("--updated")            # this is still the old one
                return
        except Exception as e:                          # an update must never stop it from starting
            up.log(f"update failed: {e!r}")
    import overlay
    update.say()
    overlay.main()


if __name__ == "__main__":
    main()

"""Starts the checker, updating it first."""
import sys

import system
import update
from paths import EXE


def selftest():
    """Exit code 0 if this copy works, 3 if only the computer's text reader is missing. Used before switching to an update."""
    import tkinter

    from PIL import Image, ImageDraw

    import checker as c
    import overlay
    import panel
    from paths import ASSETS
    tkinter.Tcl()
    panel.render("INVALID", "INVALID", ["Date: test"], None, 1.0)
    if not all((ASSETS / f).exists() for f in ("valid.wav", "invalid.wav", "alarm.wav", "logo.png")) or not overlay.main:
        return 1
    if not system.can_read():
        return 3
    im = Image.new("L", (300, 60), 255)
    ImageDraw.Draw(im).text((20, 15), "Off-Peak Return", font=panel.font("text", 26), fill=0)
    for _ in range(3):                                      # a reader that has only just started can miss
        said = " ".join(l[2] for l in c.ocr(im))
        if c.same(said, "Off-Peak Return", 80):
            return 0
        if sys.stdout:                                      # there isn't one in the Windows exe
            print(f"read {said!r} instead", flush=True)
    return 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    restarted = "--update" in sys.argv
    update.say("Starting...")
    # a second copy would press the buttons twice
    if not system.alone(15 if restarted or "--updated" in sys.argv else 0):
        update.say()
        system.message("The ticket checker is already open.")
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

"""Starts the checker, updating it first."""
import sys
import webbrowser

import system
import update
from version import VERSION


def selftest():
    """Exit code 0 if this copy works, 3 if only the computer's text reader is missing. Used before switching to an update."""
    import tkinter

    from PIL import Image, ImageDraw

    import checker as c
    import news
    import overlay
    import panel
    from paths import ASSETS
    tkinter.Tcl()
    panel.render("INVALID", "INVALID", ["Date: test"], None, 1.0)
    if not system.MAC:
        import boot
        boot.picture()
    if VERSION not in [v[0] for v in news.Changelog().all]:
        return 1
    if not c.stations.codes:
        return 1
    if not all((ASSETS / f).exists() for f in ("valid.wav", "invalid.wav", "alarm.wav", "near.wav", "logo.png")) or not overlay.main:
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
    # --update: you pressed Update now. --idle: Roblox was closed, so it's a good time. --restart: just the Restart button
    restarted, updated = "--update" in sys.argv, "--updated" in sys.argv
    waits = restarted or updated or bool({"--restart", "--idle"} & set(sys.argv))      # the last copy may still be closing
    update.say("Starting...")
    # a second copy would press the buttons twice
    if not system.alone(15 if waits else 0):
        update.say()
        system.message("The ticket checker is already open.")
        return
    screen = None
    if not system.MAC:
        try:
            from boot import Boot
            screen = Boot()
            update.heard = screen.say
            import pyi_splash                           # only there inside the .exe
            pyi_splash.close()
        except ImportError:
            pass
        except Exception as e:                          # it's only for show, so carry on without it
            update.write_log(update.DATA, f"starting window failed: {e!r}")
            update.say()
    wait = screen.wait if screen else lambda work: work()
    if not updated and (update.setting() or restarted):
        up = update.updates()
        update.say("Looking for updates...", .1)
        try:
            if wait(lambda: up.apply(restarted)):
                update.relaunch("--updated", *(["--restart"] if waits else []))     # what's loaded so far is still the old version
                return
            if restarted and system.MAC and up.look()[0]:
                webbrowser.open(update.PAGE)            # it couldn't do it, so you can
        except Exception as e:                          # an update must never stop it from starting
            up.log(f"update failed: {e!r}")
    update.say("Loading the ticket reader...", .85)

    def heavy():
        import numpy, rapidfuzz                         # noqa: F401, E401
    wait(heavy)
    import overlay
    if screen:
        overlay.main(screen)
    else:
        update.say()
        overlay.main()


if __name__ == "__main__":
    main()

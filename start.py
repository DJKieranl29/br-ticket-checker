"""Starts the checker, updating it first."""
import sys

import update

if __name__ == "__main__":
    if update.setting() or "--update" in sys.argv:
        try:
            update.Updater().apply()
        except Exception as e:                  # an update must never stop it from starting
            update.Updater().log(f"update failed: {e!r}")
    import overlay
    overlay.main()

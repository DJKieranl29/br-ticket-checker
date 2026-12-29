"""Where things live. ASSETS came with the program, DATA is yours and is kept between versions."""
import os
import sys
from pathlib import Path

EXE = bool(getattr(sys, "frozen", False))           # running as the single .exe, not from source
ASSETS = Path(getattr(sys, "_MEIPASS", "") or Path(__file__).resolve().parent)
DATA = Path(os.environ.get("BR_DATA") or (
    ASSETS if not EXE else (Path.home() / "Library/Application Support" if sys.platform == "darwin"
                            else Path(os.environ["LOCALAPPDATA"])) / "BR Ticket Checker"))
DATA.mkdir(parents=True, exist_ok=True)


def sound(name):
    """Your own sound with this name if you've put one in the data folder, else ours."""
    mine = DATA / name
    return mine if mine.exists() else ASSETS / name

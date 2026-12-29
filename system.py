"""The parts that depend on the computer: win.py or mac.py, with the same names in each."""
import sys

MAC = sys.platform == "darwin"
if MAC:
    from mac import *       # noqa: F401,F403
else:
    from win import *       # noqa: F401,F403

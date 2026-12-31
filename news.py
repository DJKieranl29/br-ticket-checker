"""What's changed in each version, and where to tell me about a problem. Both live on GitHub."""
import re
import subprocess
import threading
import urllib.request
import webbrowser
from urllib.parse import urlencode

from PIL import Image, ImageDraw

from paths import ASSETS, DATA
from version import VERSION

HOME = "https://github.com/DJKieranl29/br-ticket-checker"
RELEASES = HOME + "/releases"
CHANGES = "https://raw.githubusercontent.com/DJKieranl29/br-ticket-checker/main/CHANGELOG.md"


def read(text):
    """[(version, date, [what changed])] from CHANGELOG.md, newest first."""
    out = []
    for line in text.splitlines():
        if m := re.match(r"## v?(\d+(?:\.\d+)+)(?:\s*-\s*(.+))?$", line.strip()):
            out.append((m[1], (m[2] or "").strip(), []))
        elif out and line.startswith("- "):
            out[-1][2].append(line[2:].strip())
        elif out and line.startswith(" ") and line.strip() and out[-1][2]:       # a long line carried on
            out[-1][2][-1] += " " + line.strip()
    return [v for v in out if v[2]]


class Changelog:
    """Shows the copy that came with this version, until the one on GitHub has loaded."""

    def __init__(self, url=CHANGES):
        self.url, self.busy, self.live, self.version = url, False, False, 0
        try:
            self.all = read((ASSETS / "CHANGELOG.md").read_text(encoding="utf-8"))
        except OSError:
            self.all = []

    def load(self):
        if not self.busy:
            self.busy = True
            threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url, headers={"User-Agent": "br-ticket-checker"}), timeout=10) as r:
                got = read(r.read(1 << 20).decode("utf-8"))
            self.live = bool(got)
            self.all = got or self.all
        except (OSError, ValueError):
            self.live = False
        self.version += 1
        self.busy = False


def link(ticket=None):
    """The page for reporting a problem, with the parts we know filled in."""
    fill = {"template": "problem.yml", "version": VERSION}
    if ticket:
        said = ticket["verdict"] + (": " + "; ".join(ticket["why"]) if ticket["why"] else "")
        fill["what"] = "It got a ticket wrong." + (f" {ticket['wrong']}." if ticket.get("wrong") else "") + (f"\n{ticket['note']}" if ticket.get("note") else "")
        fill["read"] = (f"{said}\n{ticket['kind'] or '?'}, {ticket['from'] or '?'} to {ticket['to'] or '?'}, {ticket['day'] or 'no date'}"
                        f"\nFourthcard: ticket says {ticket['discount'] or 'none'}, card {ticket['card'] or 'none shown'}")
        # what it had to go on. Kept short, as a link can only be so long
        if ticket.get("game"):
            fill["read"] += f"\nThe game said: {ticket['game']['title']}"
        for name, key in (("Train", "train"), ("Stops", "stops"), ("Allowed", "allowed"), ("Not allowed", "blocked"), ("Read", "read")):
            said = ticket.get(key) or ""
            said = " ".join((", ".join(map(str, said)) if isinstance(said, list) else str(said)).split())
            if said:
                fill["read"] += f"\n{name}: {said[:600]}"
    return HOME + "/issues/new?" + urlencode(fill)


def picture(shot, name):
    """A copy of a ticket's picture to send, with the chat and player list covered up. None if there isn't one."""
    try:
        with Image.open(shot) as im:
            im = im.convert("RGB")
        W, H = im.size
        ImageDraw.Draw(im).rectangle((0, int(H * .055), int(W * .238), int(H * .735)), fill=(20, 22, 28))
        (DATA / "reports").mkdir(exist_ok=True)
        out = DATA / "reports" / f"{name}.png"
        im.save(out)
        return out
    except (OSError, TypeError):
        return None


def report(ticket=None, shot=None):
    """Open the report page, and the folder with the picture ready to drag in."""
    file = shot and picture(shot, f"ticket {ticket['id']}")
    webbrowser.open(link(ticket))
    if file:
        import system
        try:
            subprocess.Popen(["open", "-R", str(file)] if system.MAC else f'explorer /select,"{file}"')
        except OSError:
            pass
    return bool(file)

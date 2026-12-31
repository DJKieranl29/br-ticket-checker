"""Tests for the changelog and reports. Run: python test_news.py"""
import http.server
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image

import news
from version import VERSION

bad = 0


def ok(what, good, *more):
    global bad
    bad += not good
    print("ok  " if good else "FAIL", what, *(() if good else more))


mine = news.read(Path("CHANGELOG.md").read_text(encoding="utf-8"))
ok("this version is at the top of the changelog", mine[0][0] == VERSION, mine[0])
ok("every version has a date and something in it", all(d and items for _, d, items in mine))
got = news.read("# x\n\n## 2.0.0 - 1 Jan 2027\n\n- **One** thing\n  carried on\n- Two\n\n## v1.0\n- Old\n\n## Empty\n")
ok("reads one", got == [("2.0.0", "1 Jan 2027", ["**One** thing carried on", "Two"]), ("1.0", "", ["Old"])], got)

page = [b"## 9.0.0 - soon\n\n- New\n"]


class Hub(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(page[0])

    def log_message(self, *a):
        pass


hub = http.server.HTTPServer(("127.0.0.1", 0), Hub)
threading.Thread(target=hub.serve_forever, daemon=True).start()


def load(url):
    ch = news.Changelog(url)
    before = ch.all
    ch.load()
    while ch.busy:
        time.sleep(.01)
    return ch, before


at = f"http://127.0.0.1:{hub.server_port}/"
ch, before = load(at)
ok("shows its own copy, then the one on GitHub", before == mine and ch.live and ch.all[0][0] == "9.0.0", ch.all)
page[0] = b"<html>not it</html>"
ch, _ = load(at)
ok("keeps its own copy if that's nonsense", ch.all == mine and not ch.live)
hub.shutdown(); hub.server_close()
ch, _ = load(at)
ok("and with no internet", ch.all == mine and not ch.live)

t = dict(verdict="INVALID", why=["Date: 1 Jan & \"2\""], kind="Off-Peak Return", day="1 Jan 2027", discount="", card="")
t.update({"from": "Leaton", "to": "Cuffley"})
q = parse_qs(urlparse(news.link(t)).query)
form = Path(".github/ISSUE_TEMPLATE/problem.yml").read_text(encoding="utf-8")
ok("a report has the ticket filled in", 'Date: 1 Jan & "2"' in q["read"][0] and "Leaton to Cuffley" in q["read"][0] and q["version"] == [VERSION], q)
long = {**{k: "" for k in ("kind", "from", "to", "day", "discount", "card")}, "verdict": "CHECK", "why": [], "wrong": "Should be valid", "note": "The date's fine",
        "stops": ["Belmond Green"] * 200, "read": "word " * 900, "allowed": ["Off-Peak"] * 90, "blocked": [], "game": {"title": "Ticket wrongly rejected", "why": ""}}
q = parse_qs(urlparse(news.link(long)).query)
ok("and what it should have been", "Should be valid" in q["what"][0] and "The date's fine" in q["what"][0] and "wrongly rejected" in q["read"][0], q["what"])
ok("but never too long to open", len(news.link(long)) < 6000, len(news.link(long)))
ok("every part of it is on the form", all(f"id: {k}\n" in form for k in q if k != "template"), list(q))
d = Path(tempfile.mkdtemp())
news.DATA = d
Image.new("RGB", (1920, 1080), "white").save(d / "a.png")
out = news.picture(d / "a.png", "t")
im = Image.open(out)
ok("the chat and players are covered, the ticket isn't", im.getpixel((200, 400)) == (20, 22, 28) and im.getpixel((470, 400)) == (255,) * 3 and im.getpixel((100, 900)) == (255,) * 3)
ok("the saved picture isn't changed", Image.open(d / "a.png").getpixel((200, 400)) == (255,) * 3)
ok("no picture is fine", news.picture(d / "gone.webp", "t") is None)
print("failed:", bad)
raise SystemExit(bool(bad))

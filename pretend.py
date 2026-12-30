"""Draws a pretend game screen laid out like the real one, so tests need no real screenshots."""
from PIL import Image, ImageDraw

from panel import font

STOPS = (("Norrington", "06:19"), ("Freston Junction", "06:27"), ("Leaton", "06:31"), ("Belmond Green", "06:35"),
         ("Avonhill Silverton", "06:47"))
GREEN, RED = (117, 240, 117), (250, 120, 125)


def screen(ticket=True, dest=("MRF", "MEREFORD"), day="29 Dec 2026", kind="Anytime Day Return", label="VALID ON",
           rejecting=False, message="", left=0):
    im = Image.new("RGB", (1920, 1080), (24, 27, 32))
    d = ImageDraw.Draw(im)
    for i in range(0, 1920, 160):                           # something behind it all
        d.rectangle((i, 300, i + 90, 620), fill=(34 + i % 7 * 3, 38, 46))

    def text(x, y, s, size, ink="white", face="text", at="lm"):
        d.text((x, y), s, font=font(face, size), fill=ink, anchor=at)

    # schedule, bottom left
    d.rounded_rectangle((8, 867, 209, 1073), 8, fill=(45, 47, 60))
    text(44, 884, "Schedule", 15, face="semi")
    text(12, 908, "Tester's train", 13, face="semi")
    d.line((18, 934, 18, 1062), fill="white", width=2)
    for i, (name, at) in enumerate(STOPS):              # left: how many stops are behind us, crossed out
        y, r = 934 + 32 * i, 6 if i <= left else 4
        d.ellipse((18 - r, y - r, 18 + r, y + r), fill="white")
        text(32, y - (6 if i == 4 else 0), name, 13)
        text(204, y, at, 13, at="rm")
        if i < left:
            d.line((32, y, 32 + font("text", 13).getlength(name), y), fill="white")
    text(40, 1068, "Terminate", 10)
    # what's valid, bottom right
    d.rounded_rectangle((1777, 923, 1912, 1073), 8, fill=(45, 47, 60))
    for y, s, ink in ((936, "29/12/2026", "white"), (956, "Off-Peak", "white"), (968, "Returns valid up to", "white"),
                      (980, "27/01/2027", "white"), (998, "Ticket Type Validity", "white"), (1014, "+ Anytime", GREEN),
                      (1030, "+ Off-Peak", GREEN)):
        text(1782, y, s, 12, ink, "semi")
    text(1782, 1046, "- Super Off-Peak", 12, (255, 90, 90), "semi")
    d.line((1790, 1046, 1882, 1046), fill=(255, 90, 90))
    if message:
        d.rounded_rectangle((871, 28, 1049, 72), 12, fill=(45, 47, 60))
        text(960, 46, message, 17, face="semi", at="mm")
    if ticket:
        x, y, ink = 1015, 550, (25, 22, 20)
        d.rounded_rectangle((x, y, x + 298, y + 378), 8, fill=(222, 205, 185))
        text(x + 47, y + 23, day.upper(), 16, ink, "semi")
        text(x + 287, y + 23, f"NOR - {dest[0]}", 15, ink, at="rm")
        text(x + 11, y + 59, "NORRINGTON", 11, ink)
        text(x + 287, y + 59, dest[1], 11, ink, at="rm")
        text(x + 11, y + 84, "NOR", 35, ink)
        text(x + 287, y + 84, dest[0], 35, ink, at="rm")
        for yy, a, b, size in ((117, "TICKET TYPE", "ROUTE", 11), (131, kind, "Any Permitted", 13),
                               (157, "FOURTHCARD", label, 11), (171, "", day, 13)):
            text(x + 11, y + yy, a, size, ink)
            text(x + 287, y + yy, b, size, ink, at="rm")
        d.rectangle((x + 90, y + 241, x + 208, y + 370), fill=(245, 245, 245))
        text(960, 1025, "Click on an error to reject ticket", 12, at="mm")
        d.rounded_rectangle((834, 1039, 930, 1073), 17, fill=(45, 47, 60))
        text(867, 1056, "Cancel", 15, face="semi")
        d.rounded_rectangle((940, 1039, 1085, 1073), 17, fill=RED if rejecting else GREEN)
        text(972, 1056, "Reject Ticket" if rejecting else "Accept Ticket", 15, ink, "semi")
    return im

"""Sees the game as if everything were in its usual place, at its usual size.

The readers all expect the standard layout. When you've drawn a box round something because yours is different,
this takes the picture from there and resizes it, and turns places found in it back into places on the screen."""
import threading

from PIL import Image

import checker as c

PARTS = ("ticket", "types", "buttons", "message", "points", "driver")
areas = {}                  # what you've drawn: part -> [x, y, width, height], in window heights from its usual corner
_trying = threading.local()


def now():
    """What's in use: what you've drawn, or what this thread is trying out."""
    return getattr(_trying, "areas", areas)


def trying(what):
    """Use these on this thread only, so nothing else reads from the wrong place meanwhile. None to stop."""
    if what is not None:
        _trying.areas = what
    elif hasattr(_trying, "areas"):
        del _trying.areas


def sane(what, W=1920, H=1080):
    """Without any that can't be right: nothing is under half or over twice its usual size."""
    out = {}
    for part, at in what.items():
        if part in PARTS:
            u, i = usual(part, W, H), part == "points"
            if .5 <= at[2 + i] * H / (u[2 + i] - u[i]) <= 2:
                out[part] = at
    return out


def usual(part, W, H):
    """Where a part normally is: left, top, right, bottom. A ticket can be anywhere, so only its width counts."""
    k = H / 1080
    return {"ticket": (W / 2 - 149.5 * k, H / 2 - 189 * k, W / 2 + 149.5 * k, H / 2 + 189 * k),
            "types": (W - 143 * k, H - 157 * k, W - 7 * k, H - 7 * k),
            "buttons": (W / 2 - 126 * k, H - 41 * k, W / 2 + 125 * k, H - 7 * k),
            "message": (W / 2 - 89 * k, 28 * k, W / 2 + 89 * k, 103 * k),
            "points": (W - 228 * k, 12 * k, W - 126 * k, 56 * k),
            "driver": (W - 276 * k, H - 130 * k, W - 8 * k, H - 8 * k)}[part]


def scaled(part, W, H):
    """Where a part is when the game draws its boxes bigger or smaller (c.ui). The gaps round them stay the same."""
    l, t, r, b = usual(part, W, H)
    k, z, p = H / 1080, c.ui, c.px
    w, h = (r - l) * z, (b - t) * z
    if part == "points":                                # the bar along the top never changes size
        return W - 228 * p, 12 * p, W - 126 * p, 56 * p
    if part in ("types", "driver"):
        return W - 7 * p - w, H - 7 * p - h, W - 7 * p, H - 7 * p
    if part == "buttons":
        return W / 2 - 126 * k * z, H - 7 * p - h, W / 2 + 125 * k * z, H - 7 * p
    if part == "message":
        return W / 2 - w / 2, 28 * p, W / 2 + w / 2, 28 * p + h
    return W / 2 - w / 2, H / 2 - h / 2, W / 2 + w / 2, H / 2 + h / 2


def guess(H):
    """The size to go by until the timetable has been measured. The game's boxes don't grow with the window:
    they stay one size up to about 1080p, and are half as big again on a 1440p screen."""
    h = H / c.px
    z = 1080 / h if 880 < h < 1250 else 1.5 * 1080 / h if 1350 < h < 1600 else 1.0
    return 1.0 if abs(z - 1) < .045 else z


def measure(grab, box, place=()):
    """How big the game draws its boxes, going by the timetable, or None if it can't be seen."""
    W, H = box[2] - box[0], box[3] - box[1]
    k = H / 1080
    if place:
        wide = (place[1] - place[0]) * H
    else:
        top, right = int(H - 480 * k), min(W, int(360 * k))
        pic = grab((box[0], box[1] + top, box[0] + right, box[3]))
        at = next((f for scale in (3, 2) if (f := c._find(pic, scale, 0, top, H)) and f[0] > 1), None)
        if not at:
            return None
        wide = at[1][1] - at[1][0]
    z, one = wide / (201 * k), 1080 * c.px / H
    # the game's sizes go up in steps, and the writing is only found to within a few hundredths
    step = round(z / one * 4) / 4
    if step and abs(z / one / step - 1) < .06:
        z = one * step
    return None if not .6 < z < 1.8 else 1.0 if abs(z - 1) < .045 else round(z, 3)


def _corner(part, W, H):
    """What a part stays beside when the window changes size."""
    return W if part in ("types", "points", "driver") else W / 2, H if part in ("types", "buttons", "driver") else H / 2 if part == "ticket" else 0


def keep(part, W, H, rect):
    """How a drawn box is stored."""
    x, y = _corner(part, W, H)
    l, t, r, b = rect
    return [round(v / H, 5) for v in (l - x, t - y, r - l, b - t)]


def drawn(part, W, H):
    """The box you drew, or where it is at the game's own size. None if that's just the usual."""
    at = now().get(part)
    if not at:
        return scaled(part, W, H) if c.ui != 1 else None
    x, y = _corner(part, W, H)
    l, t = x + at[0] * H, y + at[1] * H
    return l, t, l + at[2] * H, t + at[3] * H


def fit(part, W, H):
    """(size, x, y): a place in the standard layout, times size, plus x and y, is where it really is."""
    d = drawn(part, W, H)
    if d is None:
        return 1, 0, 0
    u = usual(part, W, H)
    if part == "ticket":                                # it can be dragged about, so allow for its size and nothing else
        s = (d[2] - d[0]) / (u[2] - u[0])
        return s, W / 2 * (1 - s), H / 2 * (1 - s)
    if part == "points":                                # as wide as the number is long, so go by its height
        s = (d[3] - d[1]) / (u[3] - u[1])
    else:
        s = (d[2] - d[0]) / (u[2] - u[0])
    mid = lambda r, i: (r[i] + r[i + 2]) / 2
    x = d[2] - s * u[2] if part in ("types", "points", "driver") else mid(d, 0) - s * mid(u, 0)
    y = d[3] - s * u[3] if part in ("types", "driver") else d[1] - s * u[1] if part == "message" else mid(d, 1) - s * mid(u, 1)
    return s, x, y


def back(part, W, H, rect):
    """Where a box found in the standard layout really is, inside the window."""
    s, x, y = fit(part, W, H)
    l, t, r, b = rect
    return int(l * s + x), int(t * s + y), int(r * s + x), int(b * s + y)


def into(part, W, H, rect):
    """The other way round: a real place in the window, as a place in the standard layout."""
    s, x, y = fit(part, W, H)
    l, t, r, b = rect
    return int((l - x) / s), int((t - y) / s), int((r - x) / s), int((b - y) / s)


def see(grab, box, part, rect):
    """A picture of one box of the standard layout, taken from where it really is."""
    x0, y0, x1, y1 = box
    if part not in now() and c.ui == 1:
        l, t, r, b = rect
        return grab((x0 + l, y0 + t, x0 + r, y0 + b))
    W, H = x1 - x0, y1 - y0
    l, t, r, b = back(part, W, H, rect)
    size = max(1, rect[2] - rect[0]), max(1, rect[3] - rect[1])
    a = max(0, l), max(0, t), min(W, r), min(H, b)      # never look outside the game
    if a[2] - a[0] < 2 or a[3] - a[1] < 2:
        return Image.new("RGB", size)
    pic = grab((x0 + a[0], y0 + a[1], x0 + a[2], y0 + a[3]))
    if a != (l, t, r, b):
        whole_ = Image.new("RGB", (r - l, b - t))
        whole_.paste(pic, (a[0] - l, a[1] - t))
        pic = whole_
    return pic.resize(size, Image.LANCZOS) if pic.size != size else pic


def _places(W, H):
    k = H / 1080
    return {"cards": ("ticket", (int(W * .12), int(H * .12), int(W * .88), int(H * .93))),
            "types": ("types", (int(W - 187 * k), int(H - 302 * k), W, H)),
            "hint": ("buttons", (int(W / 2 - 190 * k), int(H - 80 * k), int(W / 2 + 190 * k), int(H - 42 * k))),
            "prompt": ("buttons", c.prompt_box(W, H))}


def frame(grab, box, *parts, area=None):
    """A window-sized picture with only the parts we need filled in."""
    W, H = box[2] - box[0], box[3] - box[1]
    img = Image.new("RGB", (W, H))
    for p in parts:
        if p == "schedule":
            l, r, b = area or c.table_area(W, H)
            x0, y0, x1, y1 = max(0, int(l) - 2), max(0, int(b - 327 * (r - l) / 201)), min(W, int(r) + 3), min(H, int(b) + 3)
            if x1 > x0 and y1 > y0:                     # not dragged right off the game
                img.paste(grab((box[0] + x0, box[1] + y0, box[0] + x1, box[1] + y1)), (x0, y0))
            continue
        part, rect = _places(W, H)[p]
        img.paste(see(grab, box, part, rect), rect[:2])
    return img


def whole(grab, box):
    """Everything needed to read a ticket. One grab when nothing has moved, as each one waits its turn with Windows."""
    if c.ui == 1 and not any(p in now() for p in ("ticket", "types", "buttons")):
        return grab(box)
    W, H = box[2] - box[0], box[3] - box[1]
    img = see(grab, box, "ticket", (0, 0, W, H))
    # the cards too, cut out just as frame() does it: resized any other way they'd never look the same twice
    for part, rect in _places(W, H).values():
        img.paste(see(grab, box, part, rect), rect[:2])
    return img

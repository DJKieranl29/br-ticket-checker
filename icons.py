"""The panel's icons drawn by hand, for computers without Windows' icon font."""
from math import cos, pi, sin


def draw(d, at, sign, size, ink, back):
    """Draw one centred on `at`. `size` is the font size it stands in for. `back` is the colour behind it."""
    x, y = at
    r = size / 2
    p = lambda *v: [(x + v[i] * r, y + v[i + 1] * r) for i in range(0, len(v), 2)]
    w = max(2, round(size / 9))

    def line(*v, width=w):
        pts = p(*v)
        d.line(pts, fill=ink, width=width, joint="curve")
        for px, py in (pts[0], pts[-1]):                    # round ends
            d.ellipse((px - width / 2, py - width / 2, px + width / 2, py + width / 2), fill=ink)

    if sign == "\ue73e":                                    # tick
        line(-.8, .05, -.25, .6, .8, -.55)
    elif sign == "\ue711":                                  # cross
        line(-.65, -.65, .65, .65)
        line(-.65, .65, .65, -.65)
    elif sign == "\ue7ba":                                  # warning
        line(0, -.85, .95, .8, -.95, .8, 0, -.85)
        line(0, -.25, 0, .25)
        line(0, .53, 0, .54)
    elif sign == "\ue721":                                  # magnifying glass
        d.ellipse(p(-.85, -.85) [0] + p(.4, .4)[0], outline=ink, width=w)
        line(.3, .3, .85, .85)
    elif sign == "\ue713":                                  # cog
        for i in range(8):
            a = i * pi / 4
            line(.6 * cos(a), .6 * sin(a), .88 * cos(a), .88 * sin(a), width=max(2, round(size / 5)))
        d.ellipse(p(-.68, -.68)[0] + p(.68, .68)[0], fill=ink)
        d.ellipse(p(-.32, -.32)[0] + p(.32, .32)[0], fill=back)
    elif sign == "\ue7c1":                                  # flag
        line(-.6, -.85, -.6, .9)
        line(-.6, -.75, .75, -.75, .4, -.3, .75, .15, -.6, .15)
    elif sign == "\ue8ec":                                  # ticket
        line(-.9, -.5, .9, -.5, .9, .5, -.9, .5, -.9, -.5)
        line(.3, -.45, .3, .45, width=max(1, w // 2))
    elif sign in ("\ue916", "\ue81c"):                      # clock
        d.ellipse(p(-.85, -.85)[0] + p(.85, .85)[0], outline=ink, width=w)
        line(0, -.45, 0, .05, .35, .25)
    elif sign == "\ue8ab":                                  # switch
        line(-.8, -.35, .75, -.35)
        line(.4, -.7, .75, -.35, .4, 0)
        line(.8, .4, -.75, .4)
        line(-.4, .05, -.75, .4, -.4, .75)
    elif sign == "\ue7f4":                                  # screen
        d.rounded_rectangle(p(-.9, -.75)[0] + p(.9, .45)[0], size * .08, outline=ink, width=w)
        line(0, .5, 0, .8)
        line(-.4, .8, .4, .8)
    elif sign == "\ue718":                                  # pin
        line(-.4, -.85, .4, -.85)
        line(-.28, -.8, -.28, -.1, -.6, .25, .6, .25, .28, -.1, .28, -.8)
        line(0, .3, 0, .9)
    elif sign == "\ue7be":                                  # mortarboard
        line(0, -.65, .95, -.2, 0, .25, -.95, -.2, 0, -.65)
        line(-.55, .05, -.55, .5, 0, .75, .55, .5, .55, .05)
        line(.9, -.15, .9, .5)
    elif sign == "\ue946":                                  # information
        d.ellipse(p(-.85, -.85)[0] + p(.85, .85)[0], outline=ink, width=w)
        line(0, -.05, 0, .42)
        line(0, -.42, 0, -.41)
    else:                                                   # train
        d.rounded_rectangle(p(-.65, -.9)[0] + p(.65, .55)[0], size * .16, outline=ink, width=w)
        line(-.6, -.05, .6, -.05)
        for side in (-.32, .32):
            d.ellipse(p(side - .1, .14)[0] + p(side + .1, .34)[0], fill=ink)
            line(side, .62, side * 2, .92)

#!/usr/bin/env python3
"""Build a prototype of a Tengwar font in the style of the Caslon types.

Every outline is drawn in this script: nothing comes from another font.

Usage: uv run --with fonttools==4.69.1 --with skia-pathops python build.py [output directory]

The repertoire and the code points are those of Tengwar Telcontar, without its
decorated capitals and its variation sequences.

Writes TengwarPrototype.ttf, by default to the current directory.
"""
import math
import sys
from pathlib import Path

import pathops
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen

U = 4  # Units of the font for each unit of the drawing
X, ASC, DESC = 440, 770, -300      # x-height, ascender, descender
W, T, NIB = 81, 32, math.radians(14)  # thick, hairline, pen angle
STEM = 74
REACH, NECK = 155, 18              # length of the thinning at the ends of a stroke, half-width before a drop
DROP = 25                          # radius of the drop that ends a curl

def bez(p, t):
    a, b, c, d = p; u = 1 - t
    return tuple(u**3*a[i] + 3*u*u*t*b[i] + 3*u*t*t*c[i] + t**3*d[i] for i in (0, 1))

def poly(pts):
    p = pathops.Path(); n = p.getPen(); n.moveTo(pts[0])
    for q in pts[1:]: n.lineTo(q)
    n.closePath(); return p

def curve(start, *segs):
    """A closed outline: segments of 1 point (line) or 3 points (cubic)"""
    p = pathops.Path(); n = p.getPen(); n.moveTo(start)
    for s in segs:
        n.lineTo(s[0]) if len(s) == 1 else n.curveTo(*s)
    n.closePath(); return p

def circle(x, y, r):
    k = .5523*r
    return curve((x+r, y), ((x+r, y+k), (x+k, y+r), (x, y+r)), ((x-k, y+r), (x-r, y+k), (x-r, y)),
                 ((x-r, y-k), (x-k, y-r), (x, y-r)), ((x+k, y-r), (x+r, y-k), (x+r, y)))

def ease(t):
    t = min(1, max(0, t)); return t*t*(3-2*t)

def stroke(start, *segs, w=1.0, a=1, b=1, n=28):
    """A pen stroke along a cubic skeleton. Its width depends on its direction.

    a and b shape the start and the end: up to 1, a taper to this fraction of the
    width; above 1, the radius of a round drop, after a thin neck.
    Returns a list of paths."""
    pts = []; cur = start
    for s in segs:
        for i in range(n): pts.append(bez((cur, *s), i / n))
        cur = s[-1]
    pts.append(cur); L, R = [], []
    d = [0]
    for p, q in zip(pts, pts[1:]): d.append(d[-1] + math.dist(p, q))

    def end(h, k, dist):
        reach = min(REACH if k <= 1 else 235, d[-1]/2)
        if k <= 1: return h * (k + (1-k)*ease(dist/reach))
        h = NECK + (h-NECK)*ease((dist-55)/(reach-55)) if h > NECK else h
        return k + (h-k)*ease(dist/70)

    for i, (x, y) in enumerate(pts):
        p, q = pts[max(0, i-1)], pts[min(len(pts)-1, i+1)]
        if math.dist(pts[0], pts[-1]) < 1:  # A ring: the same direction at both ends
            p = pts[-2] if i == 0 else p; q = pts[1] if i == len(pts)-1 else q
        th = math.atan2(q[1]-p[1], q[0]-p[0])
        h = w * math.hypot(W*math.sin(th-NIB), T*math.cos(th-NIB)) / 2
        h = end(end(h, a, d[i]), b, d[-1]-d[i])
        L.append((x - h*math.sin(th), y + h*math.cos(th))); R.append((x + h*math.sin(th), y - h*math.cos(th)))
    return [poly(L + R[::-1])] + ([circle(*pts[0], a)] if a > 1 else []) + ([circle(*pts[-1], b)] if b > 1 else [])

def foot(x, y, l=58, r=58):
    """A bracketed serif below the stem centered on x"""
    h = STEM/2
    if l == 0:
        return curve((x-h, y+95), ((x-h, y),), ((x-h+20, y+3), (x+20, y+5), (x+h+r, y)), ((x+h+r, y+20),),
                     ((x+h+12, y+26), (x+h, y+40), (x+h, y+95)))
    if r == 0:
        return curve((x-h, y+95), ((x-h, y+40), (x-h-12, y+26), (x-h-l, y+20)), ((x-h-l, y),), ((x-20, y+5), (x+h-20, y+3), (x+h, y)), ((x+h, y+95),))
    return curve((x-h, y+95), ((x-h, y+40), (x-h-12, y+26), (x-h-l, y+20)), ((x-h-l, y),),
                 ((x-20, y+7), (x+20, y+7), (x+h+r, y)), ((x+h+r, y+20),), ((x+h+12, y+26), (x+h, y+40), (x+h, y+95)))

def stem(x, y0, y1, serif=True, flag=62, l=58, r=58):
    """A stem with a slanted flag at the top, as on the Caslon b and p"""
    h = STEM/2
    s = [curve((x-h, y0+(60 if serif else 0)), ((x-h, y1-105),), ((x-h, y1-70), (x-h-14, y1-62), (x-h-flag, y1-52)),
               ((x-h-flag, y1-34),), ((x-h-15, y1-20), (x+5, y1-4), (x+h-8, y1+12)), ((x+h, y1+12),), ((x+h, y0+(60 if serif else 0)),))]
    return s + ([foot(x, y0, l, r)] if serif else [])

def move(ps, dx=0, dy=0, rot=False, mirror=False):
    m = (-1, 0, 0, -1, dx, dy) if rot else (-1, 0, 0, 1, dx, dy) if mirror else (1, 0, 0, 1, dx, dy)
    return [p.transform(*m) for p in ps]

def rect(x0, y0, x1, y1): return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

# ---------------------------------------------------------------- Bows and stems
# The bows are on the right of a stem centered on x = 0. Rotated by 180 degrees,
# they are the bows on the left of a stem.
STEP = 296
BAR = 44

def bow(w=330):
    """Open: an arch that curls back to a drop"""
    k = w/330
    return stroke((18, 318), ((55, 385), (110*k, 428), (178*k, 428)), ((268*k, 428), (w, 345), (w, 222)),
                  ((w, 95), (270*k, 12), (190*k, 12)), ((130*k, 12), (84*k, 48), (106*k, 106)), a=.6, b=DROP)

def arch(w=330):
    return stroke((18, 318), ((55, 385), (110, 428), (178, 428)), ((268, 428), (w, 345), (w, 235)),
                  ((w, 130), (w-22, 60), (w-75, 22)), a=.6, b=.7)

def bar(w, tail=70, start=-20):
    """The bar of the closed bows, on the baseline, with a flick at its end"""
    e = w+tail
    return [curve((start, 0), ((start+140, 5), (w-60, 2), (e, 4)), ((e+14, 30), (e+22, 56), (e+28, 84)), ((e+13, 87),),
                  ((e-8, 54), (e-30, BAR), (w-40, BAR)), ((start, BAR),))]

def bows(count, shut, tail=70):
    if not shut:
        return bow() if count == 1 else bow(300) + move(bow(300), STEP)
    if count == 1: return arch() + bar(330, tail)
    return arch(300) + move(arch(300), STEP) + bar(300+STEP, tail)

def width(count): return 330 if count == 1 else 300+STEP

def left(kind, count, shut):
    """tinco, thuule, nuumen and extended thuule, and the same with the other bows"""
    y0, y1 = {'p': (DESC, X), 'b': (0, ASC), 'n': (0, X), 'x': (DESC, ASC)}[kind]
    return stem(0, y0, y1, r=58 if y0 < 0 else 0) + bows(count, shut)

def right(kind, count, shut):
    """calma, harma, noldo and extended harma, and the same with the other bows"""
    w = width(count); h = STEM/2
    y0, y1 = {'p': (DESC, X), 'b': (0, ASC), 'n': (0, X), 'x': (DESC, ASC)}[kind]
    l, r = (58, 58) if y0 < 0 else (0, 44)
    if y1 == ASC: s = stem(w, y0, y1, l=l, r=r)
    elif shut: s = [curve((w-h, y0+60), ((w-h, X-2),), ((w-h+25, X+2), (w+h-20, X+10), (w+h, X+24)), ((w+h, y0+60),)), foot(w, y0, l, r)]
    else: s = [curve((w-h, y0+60), ((w-h, X-52),), ((w-h+18, X-30), (w+h-20, X-2), (w+h, X+22)), ((w+h, y0+60),)), foot(w, y0, l, r)]
    return move(bows(count, shut, 40), w, X-2 if shut else X, rot=True) + s

G = {}  # name: (code, parts, anchor above, anchor below)
def add(name, code, parts, top, bottom=None, **k):
    top = top if isinstance(top, tuple) else (top, X)
    bottom = bottom or (top[0], 0)
    G[name] = (code, parts, top, bottom if isinstance(bottom, tuple) else (bottom, 0), k)

NAMES = """tinco parma calma quesse ando umbar anga ungwe thuule formen harma hwesta anto ampa anca unque
nuumen malta noldo nwalme oore vala anna vilya extthuule extformen extharma exthwesta extanto extampa extanca extunque""".split()
for i, name in enumerate(NAMES):
    row, col = divmod(i, 4)
    kind, count = [('p', 1), ('p', 2), ('b', 1), ('b', 2), ('n', 2), ('n', 1), ('x', 1), ('x', 2)][row]
    parts = (left if col < 2 else right)(kind, count, col % 2 == 1)
    center = width(count)/2
    add(name, 0xE000+i, parts, center + (10 if col < 2 else -5), center + (30 if col < 2 else -30))

# ---------------------------------------------------------------- Other letters
DIAGONAL = curve((2, 350), ((22, 398), (48, 428), (82, 428)), ((114, 428), (130, 400), (142, 368)), ((228, 150),), ((176, 104),), ((72, 362),),
                 ((62, 386), (48, 392), (36, 384)), ((26, 378), (18, 364), (14, 344)))
def roomen():
    return [DIAGONAL] + stroke((116, 330), ((150, 395), (195, 428), (238, 428)), ((292, 428), (326, 388), (320, 326)),
        ((309, 232), (190, 120), (112, 18)), ((62, -48), (40, -110), (48, -170)), ((58, -245), (110, -286), (168, -286)),
        ((212, -286), (244, -258), (240, -212)), a=.6, b=DROP-2)
add('roomen', 0xE020, roomen(), 205, (290, 0))
add('arda', 0xE021, roomen() + stroke((196, 128), ((120, 120), (30, 84), (-14, 10)), w=.75, a=.8, b=22), 205, (290, 0))

def top_bar(x0, x1):
    """The waved bar of lambe and alda"""
    k = (x1-x0)/522; f = lambda x: x0 + k*x
    return curve((f(0), 352), ((f(14), 404), (f(54), 436), (f(112), 436)), ((f(222), 436), (f(322), 400), (f(422), 408)),
                 ((f(470), 412), (f(497), 432), (f(514), 462)), ((f(530), 456),), ((f(512), 398), (f(482), 356), (f(422), 352)),
                 ((f(322), 346), (f(222), 384), (f(112), 384)), ((f(62), 384), (f(34), 372), (f(14), 346)))
add('lambe', 0xE022, [top_bar(8, 530)] + stroke((222, 398), ((122, 336), (44, 226), (44, 92)), ((44, -82), (150, -210), (290, -210)),
    ((415, -210), (488, -140), (488, -62)), ((488, -20), (480, 14), (454, 36)), a=.62, b=DROP), 262, (280, 215))
add('alda', 0xE023, [top_bar(8, 480)] + stroke((214, 398), ((130, 350), (56, 280), (56, 196)), ((56, 84), (150, 62), (264, 64)),
    ((380, 66), (440, 24), (440, -62)), ((440, -160), (352, -212), (262, -212)), ((196, -212), (150, -178), (168, -124)), a=.62, b=DROP), 240, (300, -190))

def silme():
    return stroke((236, 752), ((276, 680), (262, 610), (208, 536)), ((130, 428), (40, 340), (40, 196)), ((40, 80), (104, 12), (182, 12)),
                  ((262, 12), (308, 62), (308, 122)), ((308, 158), (296, 180), (268, 194)), a=.45, b=DROP)
def esse():
    return stroke((226, 756), ((264, 694), (250, 634), (206, 576)), ((150, 502), (74, 462), (74, 376)), ((74, 304), (130, 268), (186, 268)),
                  ((236, 268), (270, 290), (278, 330)), a=.45, b=.3) + \
           stroke((160, 272), ((84, 240), (40, 190), (40, 126)), ((40, 52), (100, 12), (176, 12)), ((254, 12), (304, 52), (304, 104)),
                  ((304, 138), (292, 162), (264, 172)), a=.5, b=DROP)
add('silme', 0xE024, silme(), (365, X), 180)
add('silmenuq', 0xE025, move(silme(), 350, X, rot=True), 175, (300, -20))
add('aare', 0xE026, esse(), (365, X), 180)
add('aarenuq', 0xE027, move(esse(), 350, X, rot=True), 175, (320, -20))

def lambda_(top, leg):
    """hyarmen and yanta: a flagged diagonal, and a thin leg that starts at the height leg"""
    up = top - 432; slope = 170/(310+up)
    x = lambda y: 126 + (364+up-y)*slope  # The left side of the diagonal
    return [curve((46, 352+up), ((64, 402+up), (92, 432+up), (128, 432+up)), ((164, 432+up), (184, 404+up), (202, 370+up)), ((378, 50),),
                  ((388, 32), (404, 24), (440, 20)), ((440, 0),), ((390, 7), (310, 7), (262, 0)), ((262, 20),), ((296, 24), (306, 34), (296, 54)),
                  ((126, 364+up),), ((112, 388+up), (96, 394+up), (82, 386+up)), ((72, 380+up), (64, 368+up), (58, 346+up))),
            curve((x(leg)+8, leg), ((82, 52),), ((72, 32), (50, 24), (8, 20)), ((8, 0),), ((50, 7), (100, 7), (150, 0)), ((150, 20),),
                  ((122, 24), (112, 34), (120, 52)), ((x(leg-22)+28, leg-22),))]
add('hyarmen', 0xE028, lambda_(ASC-8, 330), (340, X), 215)
def bowl(w=330):
    """The closed bowl on the left of a stem"""
    return stroke((w-10, 326), ((w-46, 398), (w-98, 428), (w-155, 428)), ((90, 428), (36, 330), (36, 215)), ((36, 95), (90, 12), (165, 12)),
                  ((235, 12), (w-46, 60), (w-10, 132)), a=.6, b=.6)
add('hwestasin', 0xE029, bowl() + stem(330, 90, ASC, False) +
    [curve((293, 100), ((293, 30), (312, -8), (366, -8)), ((418, -8), (452, 28), (466, 84)), ((452, 88),), ((436, 52), (414, 34), (392, 34)),
           ((374, 34), (367, 48), (367, 76)), ((367, 100),))], 165, 180)
add('yanta', 0xE02A, lambda_(432, 276), 150, 215)
def ring(cx, cy, rx, ry, w=1.0):
    k = .5523
    return stroke((cx, cy+ry), ((cx-k*rx, cy+ry), (cx-rx, cy+k*ry), (cx-rx, cy)), ((cx-rx, cy-k*ry), (cx-k*rx, cy-ry), (cx, cy-ry)),
                  ((cx+k*rx, cy-ry), (cx+rx, cy-k*ry), (cx+rx, cy)), ((cx+rx, cy+k*ry), (cx+k*rx, cy+ry), (cx, cy+ry)), w=w)
add('uure', 0xE02B, ring(200, 220, 165, 208), 200)
add('longcarr', 0xE02C, stem(0, DESC, X), 0, (100, 0))
add('halla', 0xE02D, stem(0, 0, ASC, l=50, r=50), (0, ASC))
add('shortcarr', 0xE02E, stem(0, 0, X, l=50, r=50), 0)
add('extendedtelco', 0xE02F, stem(0, DESC, ASC), (0, ASC), (100, 0))
def osse():
    return stroke((290, 334), ((292, 392), (246, 428), (192, 428)), ((100, 428), (40, 330), (40, 215)), ((40, 90), (110, 12), (200, 12)),
                  ((262, 12), (306, 44), (336, 96)), a=DROP, b=.35)
add('mirroredosse', 0xE030, move(osse(), 370, mirror=True), 175)
add('wtengwa', 0xE031, stroke((66, 322), ((52, 384), (112, 428), (180, 428)), ((268, 428), (330, 345), (330, 235)), ((330, 130), (308, 60), (255, 22)),
    a=DROP, b=.7) + bar(330, 70, 20), 185)
add('atengwa', 0xE032, osse(), 185)
add('conncarr', 0xE034, stem(110, 0, X-10, l=0, r=44) + [curve((0, 384), ((14, 420), (30, 436), (60, 438)), ((340, 438),), ((332, 420), (318, 402), (296, 396)), ((60, 396),), ((36, 396), (22, 390), (10, 380)))], 170)
add('openanna', 0xE036, stem(0, 130, X, False) + stroke((0, 150), ((2, 60), (50, 12), (128, 12)), ((212, 12), (268, 62), (312, 132)), b=.6) +
    right('n', 1, False)[-2:], 160)
add('prefeanoreanqu', 0xE037, bowl() + right('p', 1, False)[-2:] + [curve((-70, 0), ((-60, 24), (-44, 40), (-20, BAR)), ((330, BAR),), ((330, 0),))], 165, 120)
add('whtengwa', 0xE039, stroke((62, 612), ((72, 700), (130, 752), (190, 752)), ((262, 752), (290, 680), (262, 590)), ((222, 450), (140, 170), (30, 14)), a=DROP-3, b=.5) +
    stroke((52, 40), ((110, 100), (160, 60), (214, 30)), ((270, 0), (330, 10), (352, 82)), a=.4, b=.35), (170, ASC), 200)

def curl_bar(x):
    """The bar of malta with a curl: it thins to meet the tail"""
    return [curve((20, 0), ((x, 0),), ((x+30, 0), (x+50, 3), (x+70, 8)), ((x+70, 32),), ((x+50, 40), (x+30, BAR), (x, BAR)), ((20, BAR),))]
def curl(x):
    """The tail below malta with a curl, from the end of its bar"""
    return stroke((x-90, 24), ((x-10, 24), (x+40, -20), (x+40, -86)), ((x+40, -160), (x-20, -206), (x-88, -206)), ((x-140, -206), (x-176, -176), (x-160, -128)), a=.8, b=DROP)
add('mhtengwa', 0xE03A, stem(0, 0, X, r=0) + arch(300) + move(arch(300), STEP) + curl_bar(530) + curl(620), 308, (560, -190))
add('beleriandicmh', 0xE03B, stem(0, 0, X, r=0) + arch() + curl_bar(260) + curl(350), 175, (290, -190))
add('angwhtengwa', 0xE03C, stem(0, 0, ASC, False) + stroke((18, 318), ((55, 385), (110, 428), (178, 428)), ((268, 428), (330, 345), (330, 235)),
    ((330, 120), (120, 70), (20, -14)), ((-50, -72), (-80, -130), (-72, -186)), ((-62, -250), (-10, -286), (44, -286)), ((88, -286), (120, -258), (114, -214)), a=.6, b=DROP-2) , 175, (240, 0))
add('vaiya', 0xE03D, ring(200, 220, 165, 208) + stroke((190, 20), ((270, 36), (320, -14), (372, 2)), ((414, 14), (438, 50), (444, 90)), a=.8, b=.35), 200)

# ---------------------------------------------------------------- Marks, around x = 0
D = 33
ACUTE = [curve((-46, 545), ((-10, 610), (18, 670), (30, 720)), ((38, 742), (84, 738), (78, 706)), ((66, 660), (10, 590), (-32, 536)))]
def dots(*c): return [circle(x, y, D) for x, y in c]
def o_curl():
    """A hairline that leans to the right, with its weight in the shoulder of the curl"""
    return [curve((-100, 498), ((-62, 580), (-22, 744), (58, 744)), ((112, 744), (128, 690), (92, 650)), ((78, 634), (46, 640), (50, 664)),
                  ((53, 680), (72, 682), (70, 698)), ((68, 710), (52, 714), (40, 710)), ((-4, 694), (-40, 590), (-78, 492)))]
def u_curl(): return stroke((-62, 656), ((-92, 696), (-52, 736), (0, 736)), ((74, 736), (84, 664), (34, 612)), ((4, 580), (-34, 556), (-76, 534)), w=.7, a=19, b=.12)
def quote(x, y): return move([curve((-26, -40), ((-4, -32), (4, -30), (28, -22)), ((28, -110),), ((28, -166), (4, -200), (-40, -214)), ((-46, -214), (-46, -208), (-40, -202)), ((-28, -180), (-26, -150), (-26, -110)))], x, y)
BARMARK = [curve((-138, 540), ((-60, 548), (60, 548), (138, 540)), ((138, 590),), ((60, 582), (-60, 582), (-138, 590)))]
ABOVE = {
    'atehta': (0xE040, dots((0, 672), (-56, 580), (56, 580)), 700), 'ytehta': (0xE042, dots((-54, 600), (54, 600)), 640),
    'itehta': (0xE044, dots((0, 600)), 640), 'etehta': (0xE046, ACUTE, 740),
    'eetehta': (0xE048, move(ACUTE, -48) + move(ACUTE, 48), 740), 'otehta': (0xE04A, o_curl(), 740), 'utehta': (0xE04C, u_curl(), 740),
    'ootehta': (0xE04E, move(o_curl(), -76) + move(o_curl(), 76), 740), 'uutehta': (0xE04F, move(u_curl(), -62) + move(u_curl(), 62), 740),
    'overbar': (0xE050, BARMARK, 590),
    'wtehta': (0xE052, stroke((-36, 716), ((-92, 700), (-104, 640), (-52, 626)), ((0, 612), (50, 652), (92, 630)), ((118, 614), (112, 574), (84, 546)), w=.85, a=.35, b=.3), 720),
    'engytehta': (0xE053, [curve((-86, 664), ((-62, 542), (62, 542), (86, 664)), ((68, 664),), ((44, 592), (-44, 592), (-68, 664)))], 660),
    'revetehta': (0xE054, move(ACUTE, mirror=True), 740),
    'yantatehta': (0xE055, [curve((-94, 542), ((-10, 694),), ((14, 694),), ((98, 542),), ((52, 542),), ((-4, 634),), ((-70, 542),))], 700),
    'invatehta': (0xE056, dots((0, 588), (-56, 680), (56, 680)), 710)}
BELOW = {
    'downatehta': (0xE041, dots((0, -172), (-56, -80), (56, -80)), -200), 'downytehta': (0xE043, dots((-54, -96), (54, -96)), -130),
    'downitehta': (0xE045, dots((0, -96)), -130), 'downetehta': (0xE047, move(ACUTE, 0, -790), -250),
    'dblunderstroke': (0xE049, move(ACUTE, -48, -790) + move(ACUTE, 48, -790), -250),
    'downotehta': (0xE04B, move(u_curl(), 0, 510, rot=True), -240), 'downutehta': (0xE04D, move(o_curl(), 0, 478, rot=True), -270),
    'underbar': (0xE051, move(BARMARK, 0, -645), -110), 'thinnas': (0xE057, quote(0, 0), -214),
    'sarincetehta': (0xE059, stroke((16, -8), ((-34, -50), (-66, -90), (-58, -140)), ((-50, -194), (8, -200), (44, -170)), w=.8, a=.6, b=.35), -200),
    'dotinside': (0xE05A, dots((0, 220)), 0),
    'tengnumdot': (0xE07D, ring(0, -116, 62, 72, w=.75), -200)}

# ---------------------------------------------------------------- S-hook, punctuation, numerals
# The hook starts to the left of its origin, to meet the letter before it
add('sarince', 0xE058, [rect(-165, 0, 130, BAR)] + stroke((90, 24), ((190, 24), (244, -18), (244, -86)), ((244, -160), (184, -206), (116, -206)),
    ((64, -206), (28, -176), (44, -128)), a=.8, b=DROP), 100, 120, lsb=-165, advance=290)
M = 220; P = 38
for i, c in enumerate([[(0, 0)], [(0, 100), (0, -100)], [(0, 150), (0, 0), (0, -150)], [(0, 120), (0, -120), (-120, 0), (120, 0)],
                       [(0, 130), (0, -130), (-130, 0), (130, 0), (0, 0)]]):
    add(f'tenginterp{i+1}', 0xE060+i, [circle(x, M+y, P) for x, y in c], 0, lsb=70, rsb=70)
add('tengexlam', 0xE065, stroke((120, 770), ((10, 650), (190, 560), (56, 370)), a=.5, b=.3), 90, lsb=70, rsb=70)
add('tenginterrog', 0xE066, stem(0, DESC, X) + stroke((18, 356), ((60, 440), (196, 450), (196, 340)), ((196, 262), (120, 236), (30, 236)), a=.7, b=.8) +
    stroke((30, 236), ((160, 240), (232, 200), (232, 118)), ((232, 10), (100, -8), (18, 52)), a=.8, b=.6), 120, 140)
add('tengparen', 0xE067, [poly([(-24, DESC), (-24, X-30), (20, X), (20, DESC+30)]), poly([(50, DESC+50), (50, X+20), (72, X+34), (72, DESC+64)]),
    poly([(-24, X-30), (72, X+34), (72, X+6), (-24, X-58)]), poly([(-24, DESC), (72, DESC+64), (72, DESC+92), (-24, DESC+28)])], 20)
WAVE = [curve((20, 192), ((90, 296), (170, 262), (228, 236)), ((290, 206), (346, 200), (398, 264)), ((410, 252),), ((344, 140), (262, 168), (206, 192)),
              ((146, 218), (92, 232), (32, 180)))]
add('tengtilde', 0xE068, WAVE, 210); add('tengdbltilde', 0xE069, move(WAVE, 0, 72) + move(WAVE, 0, -72), 210)
add('startmodechange', 0xE06A, quote(0, 790) + quote(104, 790), 50); add('endmodechange', 0xE06B, quote(0, 40) + quote(104, 40), 50)
add('bilboexclam', 0xE06C, [curve((0, 186), ((90, 190), (160, 300), (238, 440)), ((262, 440),), ((340, 300), (410, 190), (500, 186)), ((500, 150),),
    ((400, 146), (320, 236), (242, 366)), ((170, 240), (100, 146), (0, 150))), circle(246, 170, P)], 250)
def digit_bowl(last):
    segs = [((60, 344), (24, 270), (24, 176)), ((24, 58), (92, -22), (180, -22)), ((262, -22), (312, 34), (312, 104))]
    return stroke((146, 420), *segs, ((312, 142), (300, 166), (272, 182)), a=.6, b=DROP) if last else stroke((146, 420), *segs, ((312, 140), (312, 170), (314, 200)), a=.6)
def digit(n, x=0):
    e = x + 290*(n-1) + 372
    return sum((move(digit_bowl(i == n-1), x+290*i) for i in range(n)), []) + \
        [curve((x-14, X-BAR), ((x, X-10), (x+16, X), (x+44, X)), ((e, X),), ((e-12, X-24), (e-28, X-BAR), (e-54, X-BAR)))]
FOUR = stem(0, -110, ASC, False) + stroke((0, -90), ((0, -210), (36, -286), (106, -286)), ((164, -286), (204, -250), (190, -196)), w=.94, b=DROP)
SEVEN = stem(0, -110, ASC, False) + stroke((0, -90), ((0, -210), (-44, -286), (-122, -286)), ((-172, -286), (-208, -254), (-194, -206)), w=.94, b=DROP)
for i, (parts, top) in enumerate([(move(osse(), 370, mirror=True), 175), (digit(1), 175), (digit(2), 320), (digit(3), 465), (FOUR, (0, ASC)),
        (FOUR + digit(1, 72), 262), (FOUR + digit(2, 72), 407), (SEVEN, (0, ASC)), (SEVEN + bows(1, True), 175), (SEVEN + bows(2, True), 308),
        (move(silme(), 350, mirror=True), (100, ASC)), (move(esse(), 350, mirror=True), (100, ASC)),
        (ring(170, 262, 132, 166) + stroke((302, 270), ((304, 60), (240, -190), (70, -296)), b=.25), 175)]):
    add(f'tengnum{i}', 0xE070+i, parts, top, (top[0] if isinstance(top, tuple) else top, -20 if i in (1, 2, 3) else DESC if i in (4, 5, 6, 7) else 0))

# ---------------------------------------------------------------- The font
def glyph(parts, dx):
    out = pathops.Path(); parts = [p.transform(U, 0, 0, U, U*dx, 0) for p in parts]
    for p in parts: p.simplify(fix_winding=True, clockwise=True)  # Same direction: overlaps do not cancel
    pathops.union(parts, out.getPen())
    pen = TTGlyphPen(None); out.draw(Cu2QuPen(pen, 1, reverse_direction=True)); return pen.glyph()

SIDE = 36
SIDES = {'lambe': (24, 16), 'alda': (24, 22), 'hyarmen': (18, 20), 'yanta': (18, 20), 'uure': (40, 40), 'roomen': (28, 30), 'arda': (20, 30),
         'longcarr': (26, 26), 'halla': (30, 30), 'shortcarr': (30, 30), 'extendedtelco': (26, 26), 'hwestasin': (40, 14), 'vaiya': (40, 14),
         'mirroredosse': (34, 40), 'atengwa': (40, 28), 'openanna': (26, 22)}
for i, name in enumerate(NAMES):
    row, col = divmod(i, 4)  # Serifs and flicks need less room than bows
    SIDES[name] = (26, (40, 14)[col % 2]) if col < 2 else ((40, 22)[col % 2], 24)
empty = TTGlyphPen(None).glyph()
glyphs, metrics, cmap = {'.notdef': empty, 'space': empty}, {'.notdef': 400, 'space': 230}, {0x20: 'space', 0xA0: 'space'}
fea = ['languagesystem DFLT dflt;', 'table GDEF { GlyphClassDef [%s],,[%s],; } GDEF;' % (' '.join(G), ' '.join([*ABOVE, *BELOW]))]
mark, mkmk = [], {'TOP': [], 'BOT': []}
for name, (code, parts, top, bottom, k) in G.items():
    x0 = min(p.bounds[0] for p in parts); x1 = max(p.bounds[2] for p in parts)
    l, r = SIDES.get(name, (SIDE, SIDE)); dx = k.get('lsb', l) - x0
    glyphs[name] = glyph(parts, dx); cmap[code] = name
    metrics[name] = round(k.get('advance', x1 + dx + k.get('rsb', r)))
    at = lambda p: f'<anchor {round((p[0]+dx)*U)} {round(p[1]*U)}>'
    mark.append(f'pos base {name} {at(top)} mark @TOP {at(bottom)} mark @BOT;')
for group, y, cls in ((ABOVE, X, 'TOP'), (BELOW, 0, 'BOT')):
    for name, (code, parts, edge) in group.items():
        glyphs[name] = glyph(parts, 0); metrics[name] = 0; cmap[code] = name
        fea.append(f'markClass {name} <anchor 0 {y*U}> @{cls};')
        # The next mark starts 95 above the x-height, or 40 below the baseline
        mkmk[cls].append(f'pos mark {name} <anchor 0 {round((edge - (50 if y else -30))*U)}> mark @{cls};')
# Two equal marks are side by side
fea.append('feature ccmp {\n' + '\n'.join(f'sub {m} {m} by {d};' for m, d in (('etehta', 'eetehta'), ('otehta', 'ootehta'), ('utehta', 'uutehta'))) + '\n} ccmp;')
fea.append('feature mark {\n' + '\n'.join(mark) + '\n} mark;')
fea.append('feature mkmk {\n' + '\n'.join(f'lookup {c} {{ lookupflag MarkAttachmentType @{c};\n' + '\n'.join(r) + f'\n}} {c};' for c, r in mkmk.items()) + '\n} mkmk;')

BAND = 20
def profile(name):
    """The leftmost and rightmost ink of a glyph, in bands of its height"""
    code, parts, top, bottom, k = G[name]
    dx = k.get('lsb', SIDES.get(name, (SIDE,))[0]) - min(p.bounds[0] for p in parts); lo, hi = {}, {}
    for part in parts:
        for contour in part.contours:
            at = first = None
            for verb, pts in contour.segments:
                if verb == 'moveTo': at = first = pts[0]; continue
                if verb in ('closePath', 'endPath'): pts = (first,)
                if verb == 'curveTo': line = [bez((at, *pts), t/12) for t in range(1, 13)]
                elif verb == 'qCurveTo': line = [at] + list(pts)
                else: line = [pts[-1]]
                for q in line:
                    n = max(1, int(abs(q[1]-at[1])/8))
                    for i in range(n+1):
                        x = at[0] + (q[0]-at[0])*i/n + dx; b = round((at[1] + (q[1]-at[1])*i/n)/BAND)
                        lo[b] = min(lo.get(b, x), x); hi[b] = max(hi.get(b, x), x)
                    at = q
    return lo, hi

# Keep the smallest distance between two letters in a range. The s-hook touches the letter before it.
NEAR, FAR = 46, 72
letters = [n for n in G if 0xE000 <= G[n][0] <= 0xE03D]
profiles = {n: profile(n) for n in letters}; pairs = []
for a in letters:
    for b in letters:
        gaps = [metrics[a] - x + profiles[b][0][y+e] for y, x in profiles[a][1].items() for e in (-1, 0, 1) if y+e in profiles[b][0]]
        if not gaps: continue
        kern = NEAR - min(gaps) if min(gaps) < NEAR else FAR - min(gaps) if min(gaps) > FAR else 0
        kern = max(-60, min(60, kern))
        if abs(kern) >= 6: pairs.append(f'pos {a} {b} {round(kern*U)};')
fea.append('feature kern {\nlookupflag IgnoreMarks;\n' + '\n'.join(pairs) + '\n} kern;')

fb = FontBuilder(1000*U, isTTF=True); fb.setupGlyphOrder(list(glyphs)); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics({n: (a*U, getattr(fb.font['glyf'][n], 'xMin', 0)) for n, a in metrics.items()})
fb.setupHorizontalHeader(ascent=950*U, descent=-400*U)
fb.setupOS2(sTypoAscender=950*U, sTypoDescender=-400*U, usWinAscent=950*U, usWinDescent=400*U)
fb.setupNameTable({'familyName': 'Tengwar Prototype', 'styleName': 'Regular'}); fb.setupPost()
fb.addOpenTypeFeatures('\n'.join(fea))
output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path()
fb.save(output / 'TengwarPrototype.ttf')

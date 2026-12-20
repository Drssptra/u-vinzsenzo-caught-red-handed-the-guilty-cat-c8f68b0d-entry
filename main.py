#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A pure-stdlib cartoon renderer. It draws one 1024x1024 PNG of an orange
tabby sitting on a kitchen table beside a freshly knocked-over coffee mug,
whistling and looking anywhere but at the spill, above a sign insisting it
was like that when he got here. Rendered at 2x and box-downscaled for
anti-aliasing; PNG encoded with zlib/struct only.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW, SH = W * SS, H * SS
BUF = bytearray(SW * SH * 3)

# palette -----------------------------------------------------------------
INK      = (58, 34, 24)     # warm dark-brown outline
WALL_TOP = (250, 222, 168)
WALL_BOT = (238, 183, 116)
TILE     = (112, 178, 168)
TILE_D   = (86, 150, 142)
CREAM    = (255, 246, 226)
CLOTH    = (252, 240, 214)
CLOTH_R  = (206, 74, 62)
WOOD     = (146, 90, 52)
WOOD_D   = (106, 62, 36)
WOOD_L   = (178, 118, 72)
CAT      = (243, 146, 55)   # orange tabby
CAT_L    = (252, 180, 96)
CAT_D    = (205, 102, 32)
CAT_CREAM = (255, 230, 196)
PINK     = (244, 130, 140)
NOSE     = (214, 74, 92)
COFFEE   = (74, 40, 20)
COFFEE_L = (122, 72, 36)
COFFEE_D = (46, 24, 12)
MUG      = (38, 132, 158)   # teal mug pops against the orange cat
MUG_L    = (86, 178, 198)
MUG_D    = (24, 92, 116)
WHITE    = (255, 255, 250)
GREY     = (150, 152, 158)
GOLD     = (250, 196, 64)
LEAF     = (84, 160, 84)


def _span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0)); x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    if alpha >= 255:
        BUF[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
    else:
        a = alpha / 255.0
        r, g, b = col
        for _ in range(x0, x1 + 1):
            BUF[i]     = int(BUF[i]     * (1 - a) + r * a)
            BUF[i + 1] = int(BUF[i + 1] * (1 - a) + g * a)
            BUF[i + 2] = int(BUF[i + 2] * (1 - a) + b * a)
            i += 3


def rect(x, y, w, h, col, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS - 1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, cx - dx, cx + dx, col, alpha)


def circle(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha)


def poly(points, col, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, nodes[i], nodes[i + 1], col, alpha)


def line(x1, y1, x2, y2, w, col, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(1.0, w * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, alpha)


def curve(points, w, col, alpha=255):
    """Smooth polyline through points (Catmull-Rom-ish via subdivision)."""
    pts = points
    for i in range(len(pts) - 1):
        p0 = pts[max(0, i - 1)]; p1 = pts[i]; p2 = pts[i + 1]
        p3 = pts[min(len(pts) - 1, i + 2)]
        prev = None
        for s in range(17):
            t = s / 16; t2 = t * t; t3 = t2 * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            if prev:
                line(prev[0], prev[1], x, y, w, col, alpha)
            prev = (x, y)


def outline_poly(points, w, col=INK):
    for i in range(len(points)):
        a = points[i]; b = points[(i + 1) % len(points)]
        line(a[0], a[1], b[0], b[1], w, col)


def rrect(x, y, w, h, r, col, alpha=255):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def blob(cx, cy, rx, ry, wobble, seed, col, alpha=255):
    pts = []
    for i in range(28):
        a = i / 28 * 2 * math.pi
        k = 1 + wobble * math.sin(a * 3 + seed) + wobble * 0.6 * math.sin(a * 5 + seed * 2)
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    poly(pts, col, alpha)
    return pts


# tiny stroke font ---------------------------------------------------------
# Each glyph: list of strokes, each stroke a list of (x, y) in a 0..1 box
# (y down). Bold round-capped strokes read like marker lettering.
FONT = {
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    'B': [[(0, 0), (0, 1)], [(0, 0), (.62, 0), (.85, .22), (.62, .48), (0, .48)],
          [(0, .48), (.7, .48), (.95, .74), (.7, 1), (0, 1)]],
    'C': [[(.95, .2), (.6, 0), (.25, .08), (0, .4), (0, .65), (.3, .95), (.65, 1), (.95, .8)]],
    'D': [[(0, 0), (0, 1)], [(0, 0), (.55, 0), (.95, .3), (.95, .7), (.55, 1), (0, 1)]],
    'E': [[(.9, 0), (0, 0), (0, 1), (.9, 1)], [(0, .5), (.7, .5)]],
    'F': [[(.9, 0), (0, 0), (0, 1)], [(0, .5), (.7, .5)]],
    'G': [[(.95, .2), (.6, 0), (.25, .08), (0, .4), (0, .65), (.3, .95), (.7, 1),
           (.95, .8), (.95, .55), (.55, .55)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'I': [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    'J': [[(.85, 0), (.85, .75), (.6, 1), (.2, .95), (0, .7)]],
    'K': [[(0, 0), (0, 1)], [(.9, 0), (0, .55)], [(.25, .38), (.95, 1)]],
    'L': [[(0, 0), (0, 1), (.9, 1)]],
    'M': [[(0, 1), (0, 0), (.5, .55), (1, 0), (1, 1)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': [[(.5, 0), (.9, .12), (1, .5), (.9, .88), (.5, 1), (.1, .88), (0, .5), (.1, .12), (.5, 0)]],
    'P': [[(0, 1), (0, 0), (.65, 0), (.95, .25), (.65, .52), (0, .52)]],
    'Q': [[(.5, 0), (.9, .12), (1, .5), (.9, .88), (.5, 1), (.1, .88), (0, .5), (.1, .12), (.5, 0)],
          [(.6, .7), (1, 1.05)]],
    'R': [[(0, 1), (0, 0), (.65, 0), (.95, .25), (.65, .52), (0, .52)], [(.45, .52), (.95, 1)]],
    'S': [[(.9, .15), (.55, 0), (.15, .1), (.05, .35), (.4, .52), (.85, .62), (.95, .85),
           (.6, 1), (.1, .9)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'U': [[(0, 0), (0, .7), (.25, .97), (.75, .97), (1, .7), (1, 0)]],
    'V': [[(0, 0), (.5, 1), (1, 0)]],
    'W': [[(0, 0), (.22, 1), (.5, .3), (.78, 1), (1, 0)]],
    'X': [[(0, 0), (1, 1)], [(1, 0), (0, 1)]],
    'Y': [[(0, 0), (.5, .45), (1, 0)], [(.5, .45), (.5, 1)]],
    'Z': [[(0, 0), (1, 0), (0, 1), (1, 1)]],
    '!': [[(.5, 0), (.5, .68)]],
    '?': [[(.15, .18), (.45, 0), (.8, .12), (.85, .38), (.5, .55), (.5, .72)]],
    "'": [[(.5, 0), (.42, .25)]],
    '.': [],
    '-': [[(.1, .5), (.9, .5)]],
    ' ': [],
}


def text_width(s, size):
    return len(s) * size * 0.78


def draw_text(s, cx, y, size, col, weight=None, align_center=True):
    w = weight or max(3.0, size * 0.16)
    total = text_width(s, size)
    x = cx - total / 2 if align_center else cx
    for ch in s.upper():
        glyph = FONT.get(ch, [])
        for stroke in glyph:
            pts = [(x + px * size * 0.66, y + py * size) for px, py in stroke]
            for i in range(len(pts) - 1):
                line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col)
            if len(pts) == 1:
                circle(pts[0][0], pts[0][1], w / 2, col)
        if ch == '!':
            circle(x + size * 0.33, y + size * 0.95, w * 0.62, col)
        if ch == '?':
            circle(x + size * 0.33, y + size * 0.95, w * 0.62, col)
        if ch == '.':
            circle(x + size * 0.33, y + size * 0.95, w * 0.62, col)
        x += size * 0.78
    return total


# scene --------------------------------------------------------------------
def background():
    for yy in range(H):
        t = yy / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        rect(0, yy, W, 1.2, col)
    # sun rays from the window, soft
    poly([(60, 90), (330, 90), (760, 660), (240, 660)], (255, 240, 190), 60)
    # teal tile band behind the table
    rect(0, 470, W, 190, TILE)
    for x in range(0, W + 1, 86):
        line(x, 470, x, 660, 4, TILE_D)
    for y in (533, 597):
        line(0, y, W, y, 4, TILE_D)
    rect(0, 462, W, 10, WOOD_D)
    # window, top left, morning sun
    rrect(52, 48, 252, 300, 18, INK)
    rrect(64, 60, 228, 276, 12, (174, 222, 238))
    circle(238, 128, 42, GOLD)
    circle(238, 128, 54, GOLD, 70)
    ellipse(140, 150, 62, 26, WHITE, 220)
    ellipse(190, 132, 48, 22, WHITE, 220)
    ellipse(120, 268, 84, 30, (120, 190, 110))
    ellipse(240, 282, 76, 26, (100, 172, 96))
    line(178, 60, 178, 336, 12, INK)
    line(64, 198, 292, 198, 12, INK)
    # curtains
    poly([(52, 48), (118, 48), (96, 210), (70, 330), (52, 330)], CLOTH_R)
    poly([(304, 48), (242, 48), (262, 210), (288, 330), (304, 330)], CLOTH_R)
    for x in (72, 92):
        curve([(x, 60), (x - 6, 180), (x - 2, 320)], 5, (170, 48, 42))
    for x in (286, 266):
        curve([(x, 60), (x + 6, 180), (x + 2, 320)], 5, (170, 48, 42))
    rect(40, 36, 276, 14, WOOD_D)
    # wall clock, top right: 7:03, crime o'clock
    circle(896, 140, 84, INK)
    circle(896, 140, 74, CREAM)
    for i in range(12):
        a = i / 12 * 2 * math.pi
        r1 = 60 if i % 3 == 0 else 66
        line(896 + r1 * math.sin(a), 140 - r1 * math.cos(a),
             896 + 70 * math.sin(a), 140 - 70 * math.cos(a), 5 if i % 3 == 0 else 3, INK)
    line(896, 140, 896 - 34, 140 + 26, 9, INK)      # hour hand near 7
    line(896, 140, 896 + 14, 140 - 58, 6, INK)      # minute hand
    circle(896, 140, 8, CLOTH_R)
    # house-rules sign: the rule being broken
    rrect(716, 262, 276, 128, 14, INK)
    rrect(726, 272, 256, 108, 10, CREAM)
    draw_text("NO CATS", 854, 284, 42, CLOTH_R)
    draw_text("ON THE TABLE", 854, 336, 26, INK)
    # little shelf with jars, mid left
    rect(36, 428, 240, 14, WOOD_D)
    for jx, jc, jh in ((66, MUG, 62), (140, GOLD, 48), (206, CLOTH_R, 56)):
        rrect(jx, 428 - jh, 52, jh, 8, jc)
        rect(jx - 3, 428 - jh - 12, 58, 14, WOOD_D)
        rect(jx + 8, 428 - jh + 12, 12, jh - 24, WHITE, 90)
    # hanging plant, top centre-right
    line(640, 0, 640, 66, 5, INK)
    poly([(596, 66), (684, 66), (668, 122), (612, 122)], (196, 96, 58))
    for dx, dy in ((-46, 30), (-24, 52), (0, 60), (26, 50), (48, 26), (-58, -2), (60, -4)):
        curve([(640, 70), (640 + dx * 0.6, 70 + dy * 0.4), (640 + dx, 70 + dy)], 7, LEAF)
        ellipse(640 + dx, 70 + dy, 15, 9, LEAF)


def table():
    # tabletop with a checked cloth, front edge, wooden apron
    poly([(0, 652), (W, 652), (W, 896), (0, 896)], CLOTH)
    for x in range(-200, W + 200, 128):     # cloth stripes, slight perspective
        poly([(x, 652), (x + 34, 652), (x + 66, 896), (x + 18, 896)], CLOTH_R, 120)
    for y, hgt in ((716, 20), (806, 26)):
        rect(0, y, W, hgt, CLOTH_R, 120)
    line(0, 652, W, 652, 6, (196, 150, 104))
    rect(0, 896, W, 128, WOOD)
    for x in range(0, W, 170):
        line(x, 896, x, 1024, 5, WOOD_D)
    rect(0, 896, W, 12, WOOD_D)
    for i in range(26):                     # wood grain
        gy = 918 + (i * 37) % 96
        gx = (i * 173) % 980
        curve([(gx, gy), (gx + 60, gy + 3), (gx + 130, gy)], 3, WOOD_L, 130)


def spill_and_props():
    # the great coffee spill: pool, splash crown, runnels to the edge
    blob(812, 806, 196, 62, 0.16, 1.7, COFFEE)
    blob(812, 800, 168, 50, 0.14, 4.2, COFFEE_L)
    blob(800, 794, 120, 34, 0.12, 2.9, COFFEE)
    blob(628, 838, 92, 30, 0.2, 0.6, COFFEE)
    blob(628, 834, 66, 20, 0.18, 3.3, COFFEE_L)
    for sx, sy, sr in ((612, 760, 13), (660, 724, 9), (958, 748, 11),
                       (990, 806, 8), (586, 806, 8), (700, 866, 10),
                       (928, 868, 12), (1010, 866, 7)):
        circle(sx, sy, sr, COFFEE)
        circle(sx - sr * 0.3, sy - sr * 0.3, sr * 0.35, COFFEE_L)
    # splash droplets mid-air off the mug rim
    for sx, sy, sr in ((940, 640, 10), (978, 606, 7), (906, 606, 6), (1002, 668, 6)):
        circle(sx, sy, sr, COFFEE)
        circle(sx - sr * 0.3, sy - sr * 0.3, sr * 0.35, COFFEE_L)
    # runnels over the front edge + drips
    for dx, ln in ((700, 74), (790, 104), (884, 62), (962, 88)):
        curve([(dx, 872), (dx + 4, 896), (dx, 896 + ln)], 15, COFFEE)
        ellipse(dx, 902 + ln, 11, 17, COFFEE)
        circle(dx - 3, 896 + ln, 4, COFFEE_L)
    # glossy highlights on the pool
    curve([(700, 786), (790, 772), (880, 784)], 7, (196, 138, 84), 170)
    curve([(660, 830), (720, 822), (770, 830)], 5, (196, 138, 84), 150)
    # scattered coffee beans
    for bx, by, ang in ((596, 712, .6), (648, 690, 2.1), (926, 706, 1.2),
                        (566, 776, 2.8), (982, 770, .3), (742, 700, 1.7),
                        (540, 850, 1.0), (1004, 828, 2.4)):
        dx, dy = math.cos(ang) * 11, math.sin(ang) * 11
        line(bx - dx, by - dy, bx + dx, by + dy, 21, (92, 54, 30))
        curve([(bx - dx * .8, by - dy * .8), (bx, by), (bx + dx * .8, by + dy * .8)],
              4, COFFEE_D)
    # toppled spoon, flung clear of the spill
    curve([(452, 862), (516, 842), (568, 830)], 9, GREY)
    ellipse(592, 826, 30, 15, (196, 200, 206))
    ellipse(592, 824, 20, 9, GREY)
    # sugar cubes, one dissolving in the spill
    for cx, cy in ((612, 694), (650, 716)):
        rrect(cx, cy, 34, 34, 6, WHITE)
        outline_poly([(cx, cy), (cx + 34, cy), (cx + 34, cy + 34), (cx, cy + 34)], 4, GREY)
    rrect(852, 828, 32, 26, 8, (226, 196, 164))
    # plate with a croissant, untouched, stage left
    ellipse(150, 836, 128, 34, INK, 60)
    ellipse(150, 828, 128, 34, WHITE)
    ellipse(150, 826, 96, 24, (232, 236, 240))
    for i, (cx, cy, r) in enumerate(((92, 812, 30), (132, 800, 38), (176, 802, 36), (212, 814, 27))):
        circle(cx, cy, r, (216, 146, 66))
        curve([(cx - r * .6, cy - r * .5), (cx, cy - r * .9), (cx + r * .6, cy - r * .5)],
              6, (176, 104, 40))
    # jam jar
    rrect(58, 700, 62, 84, 10, (188, 40, 66))
    rect(54, 686, 70, 20, 0, CLOTH_R) if False else rrect(54, 686, 70, 20, 6, CLOTH_R)
    rect(68, 714, 13, 54, WHITE, 100)
    # steam curls rising off the spill
    for sx in (962,):
        curve([(sx, 740), (sx - 18, 694), (sx + 16, 652), (sx - 10, 606)],
              7, (220, 238, 240), 120)


def paw_print(x, y, s, ang, col=COFFEE):
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(dx, dy):
        return (x + (dx * ca - dy * sa) * s, y + (dx * sa + dy * ca) * s)
    px, py = rot(0, 8)
    ellipse(px, py, 15 * s, 12 * s, col)
    for dx, dy in ((-17, -8), (-6, -15), (6, -15), (17, -8)):
        px, py = rot(dx, dy)
        ellipse(px, py, 6.5 * s, 8.5 * s, col)


def cat():
    # tail curling round the front, tip twitching
    curve([(238, 800), (150, 852), (196, 906), (330, 908), (430, 884)], 54, INK)
    curve([(238, 800), (150, 852), (196, 906), (330, 908), (430, 884)], 42, CAT)
    for tx, ty in ((196, 884), (262, 900), (336, 900)):
        line(tx, ty - 18, tx + 6, ty + 18, 11, CAT_D)
    ellipse(448, 880, 34, 24, CAT_CREAM)            # tail tip
    # body: big sitting loaf
    ellipse(428, 726, 212, 196, INK)
    ellipse(428, 720, 202, 188, CAT)
    ellipse(428, 776, 118, 128, CAT_CREAM)          # belly
    for sx, sy, ex, ey in ((252, 660, 300, 690), (244, 724, 296, 742),
                           (604, 660, 556, 690), (612, 724, 560, 742)):
        curve([(sx, sy), ((sx + ex) / 2, (sy + ey) / 2 + 8), (ex, ey)], 15, CAT_D)
    # haunches + front feet planted innocently
    ellipse(272, 842, 92, 58, INK); ellipse(272, 838, 84, 52, CAT)
    ellipse(584, 842, 92, 58, INK); ellipse(584, 838, 84, 52, CAT)
    for fx in (352, 504):
        ellipse(fx, 896, 56, 30, INK)
        ellipse(fx, 892, 50, 26, CAT_CREAM)
        for tx in (-18, 0, 18):
            line(fx + tx, 876, fx + tx, 896, 5, CAT_D)
    # left paw pressed to the chest: "who, me?"
    curve([(292, 688), (330, 742), (392, 758)], 60, INK)
    curve([(292, 688), (330, 742), (392, 758)], 48, CAT)
    ellipse(414, 760, 44, 38, INK)
    ellipse(414, 758, 37, 32, CAT_CREAM)
    for tx, ty in ((388, 730), (414, 724), (440, 730)):
        circle(tx, ty, 14, INK); circle(tx, ty, 10, CAT_CREAM)
        ellipse(tx, ty + 1, 5, 7, PINK)
    ellipse(414, 768, 16, 12, PINK)
    # flattened guilty ears, pointing sideways-down
    left_ear = [(300, 300), (128, 356), (168, 452), (292, 430)]
    right_ear = [(556, 300), (728, 356), (688, 452), (564, 430)]
    for ear in (left_ear, right_ear):
        poly(ear, INK)
        cx = sum(p[0] for p in ear) / 4; cy = sum(p[1] for p in ear) / 4
        inner = [(cx + (x - cx) * 0.78, cy + (y - cy) * 0.78) for x, y in ear]
        poly(inner, CAT)
        inner2 = [(cx + (x - cx) * 0.5, cy + (y - cy) * 0.5) for x, y in ear]
        poly(inner2, PINK)
    # head
    ellipse(428, 428, 238, 208, INK)
    ellipse(428, 422, 228, 200, CAT)
    # forehead tabby stripes
    for sx, ex in ((368, 356), (428, 428), (488, 500)):
        curve([(sx, 238), ((sx + ex) / 2, 282), (ex, 322)], 17, CAT_D)
    for sx, sy, ex, ey in ((222, 470, 282, 486), (226, 528, 288, 530),
                           (634, 470, 574, 486), (630, 528, 568, 530)):
        curve([(sx, sy), ((sx + ex) / 2, (sy + ey) / 2 + 6), (ex, ey)], 14, CAT_D)
    # cream muzzle
    ellipse(428, 540, 128, 84, CAT_CREAM)
    # huge eyes, pupils slid hard LEFT, away from the mug
    for ex in (336, 520):
        ellipse(ex, 428, 74, 88, INK)
        ellipse(ex, 424, 66, 80, WHITE)
    for ex in (336, 520):
        circle(ex - 38, 398, 30, (64, 140, 72))     # green iris, far left-up
        circle(ex - 38, 398, 30, INK, 0)
        ellipse(ex - 38, 398, 13, 24, INK)          # pupil
        circle(ex - 48, 384, 9, WHITE)              # glint
        circle(ex - 26, 414, 4, WHITE)
    # upper lids: half-mast, shifty
    for ex in (336, 520):
        curve([(ex - 68, 392), (ex, 348), (ex + 68, 392)], 13, INK)
    # raised innocent brows, arched high
    curve([(262, 322), (336, 282), (410, 318)], 14, INK)
    curve([(446, 318), (520, 282), (594, 322)], 14, INK)
    # nose + whistling mouth (small o, off to the innocent side)
    poly([(404, 512), (452, 512), (428, 540)], NOSE)
    outline_poly([(404, 512), (452, 512), (428, 540)], 5, INK)
    curve([(428, 540), (428, 558), (404, 572)], 7, INK)
    ellipse(372, 584, 26, 32, INK)
    ellipse(372, 584, 17, 23, (120, 44, 52))
    ellipse(372, 596, 11, 9, PINK)
    # cheek blush + whiskers (right ones drooping guiltily)
    ellipse(268, 548, 40, 22, PINK, 130)
    ellipse(588, 548, 40, 22, PINK, 130)
    for wy, ey in ((520, 496), (548, 548), (576, 600)):
        curve([(316, wy), (220, (wy + ey) / 2), (128, ey)], 6, WHITE)
        curve([(540, wy), (636, (wy + ey) / 2 + 14), (728, ey + 34)], 6, WHITE)
    # sweat drop of pure innocence
    poly([(648, 300), (622, 356), (674, 356)], (120, 200, 235))
    circle(648, 356, 26, (120, 200, 235))
    circle(638, 348, 8, WHITE)
    # whistled music notes drifting left, away from the crime
    for nx, ny, s in ((150, 560, 1.0), (96, 470, 0.8), (196, 452, 0.62)):
        ellipse(nx, ny, 17 * s, 13 * s, INK)
        line(nx + 15 * s, ny - 4, nx + 15 * s, ny - 62 * s, 7 * s, INK)
        curve([(nx + 15 * s, ny - 62 * s), (nx + 44 * s, ny - 52 * s),
               (nx + 40 * s, ny - 24 * s)], 8 * s, INK)
    # coffee splatter on the chest: Exhibit A
    for sx, sy, sr in ((500, 668, 11), (536, 700, 7), (478, 706, 6), (522, 640, 5)):
        circle(sx, sy, sr, COFFEE)


def raised_paw_and_mug():
    # right foreleg still raised mid-air, reaching toward the mug it
    # definitely did not touch; motion arcs sell the freeze-frame
    for r in (92, 126):
        pts = [(706 + r * math.cos(a), 614 + r * math.sin(a))
               for a in [math.radians(d) for d in range(-64, -18, 6)]]
        for i in range(len(pts) - 1):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 6, INK, 90)
    curve([(548, 690), (636, 640), (700, 612)], 62, INK)
    curve([(548, 690), (636, 640), (700, 612)], 50, CAT)
    curve([(612, 652), (640, 632), (664, 620)], 12, CAT_D)
    # the paw itself, toes spread, coffee on the pads
    ellipse(724, 602, 52, 46, INK)
    ellipse(724, 600, 45, 40, CAT_CREAM)
    for tx, ty in ((692, 566), (722, 556), (752, 566)):
        circle(tx, ty, 17, INK); circle(tx, ty, 13, CAT_CREAM)
        ellipse(tx, ty + 2, 7, 9, PINK)
    ellipse(724, 612, 20, 15, PINK)
    circle(700, 626, 9, COFFEE)
    circle(744, 630, 6, COFFEE)
    # coffee drip falling from the paw
    curve([(712, 648), (712, 676)], 7, COFFEE)
    ellipse(712, 690, 9, 14, COFFEE)
    # ---- the knocked-over mug, on its side, mouth to the right ----
    # shadow + body (tapered cylinder lying down)
    ellipse(822, 800, 158, 34, INK, 70)
    # handle first (behind the body), flipped up toward the paw
    curve([(782, 652), (762, 596), (816, 580), (842, 622), (836, 646)], 24, INK)
    curve([(782, 652), (762, 596), (816, 580), (842, 622), (836, 646)], 13, MUG)
    body = [(712, 660), (884, 630), (912, 768), (730, 800)]
    poly(body, INK)
    inner = [(723, 671), (876, 643), (901, 760), (740, 790)]
    poly(inner, MUG)
    # stripes + shine on the mug
    curve([(772, 660), (784, 722), (790, 790)], 22, MUG_L)
    curve([(828, 650), (838, 714), (844, 778)], 14, CREAM)
    curve([(748, 666), (757, 724), (764, 794)], 8, MUG_D)
    # coffee-bean emblem on the mug, so it reads as a coffee mug at a glance
    ellipse(806, 722, 21, 27, CREAM)
    curve([(806, 700), (794, 722), (806, 744)], 6, COFFEE)
    # base (left end) with a coffee ring stain
    ellipse(726, 730, 27, 70, INK)
    ellipse(726, 730, 20, 62, MUG_D)
    ellipse(726, 730, 12, 46, MUG)
    # mouth (right end): dark coffee inside, pouring out
    ellipse(898, 699, 36, 72, INK)
    ellipse(898, 699, 29, 64, CREAM)
    ellipse(900, 701, 23, 56, COFFEE_D)
    ellipse(893, 672, 10, 22, COFFEE_L)
    # coffee sheet pouring from the mouth into the pool
    poly([(888, 728), (932, 740), (968, 810), (902, 816), (880, 768)], COFFEE)
    curve([(906, 744), (936, 780), (950, 808)], 9, COFFEE_L)
    # paw prints in the spill, leading from mug back to the cat
    paw_print(668, 790, 1.0, -0.5)
    paw_print(606, 824, 0.92, -0.9)
    paw_print(872, 842, 0.85, 0.7)


def caption_sign():
    # the cat's official statement, propped at the front of the table
    rrect(196, 876, 632, 132, 20, INK)
    rrect(208, 888, 608, 108, 14, CREAM)
    for nx in (232, 792):
        circle(nx, 910, 7, GREY)
    draw_text("IT WAS LIKE THAT", 512, 894, 38, INK)
    draw_text("WHEN I GOT HERE!", 512, 940, 38, CLOTH_R)


def frame():
    for i in range(10):
        a = 90 - i * 9
        rect(0, i * 2, W, 2, INK, a)
        rect(0, H - 2 - i * 2, W, 2, INK, a)
        rect(i * 2, 0, 2, H, INK, a)
        rect(W - 2 - i * 2, 0, 2, H, INK, a)


def render():
    background()
    table()
    spill_and_props()
    cat()
    raised_paw_and_mug()
    caption_sign()
    frame()


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * SW * 3
        row1 = (2 * y + 1) * SW * 3
        out = bytearray(W * 3)
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            j = 3 * x
            out[j]     = (BUF[i0]     + BUF[i0 + 3] + BUF[i1]     + BUF[i1 + 3]) >> 2
            out[j + 1] = (BUF[i0 + 1] + BUF[i0 + 4] + BUF[i1 + 1] + BUF[i1 + 4]) >> 2
            out[j + 2] = (BUF[i0 + 2] + BUF[i0 + 5] + BUF[i1 + 2] + BUF[i1 + 5]) >> 2
        raw += out

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png")
    print(f"wrote /output/entry.png ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""High Noon on the Rug - wordless robot-vacuum vs. stubborn sock tug-of-war.

Pure standard library. Renders a 1024x1024 PNG with a small custom
rasterizer (2x supersampling, box downsample) and a zlib/struct PNG writer.
No text, letters, numbers or captions anywhere in the image.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2

INK = (43, 32, 28)
WALL = (250, 236, 205)
WALL_SHADE = (240, 219, 182)
FLOOR = (205, 144, 88)
FLOOR_DARK = (176, 112, 62)
RUG = (198, 92, 62)
RUG_LIGHT = (226, 132, 86)
RUG_CREAM = (248, 218, 168)
TEAL = (22, 140, 142)
TEAL_DARK = (12, 94, 104)
TEAL_LIGHT = (96, 200, 192)
CREAM = (255, 248, 232)
SOCK = (253, 246, 228)
SOCK_SHADE = (234, 216, 184)
RED = (208, 52, 48)
RED_DARK = (158, 34, 36)
BROWN = (130, 80, 44)
BROWN_DARK = (92, 54, 30)
TAN = (224, 186, 122)
SAGE = (146, 168, 134)
SAGE_DARK = (110, 134, 102)
SAGE_LIGHT = (172, 192, 158)
SKY = (192, 228, 234)
SUN = (255, 216, 98)
DUST = (246, 228, 198)
YELLOW = (242, 194, 72)
GREEN = (70, 142, 82)


class Canvas:
    def __init__(self, w, h, ss):
        self.w, self.h, self.ss = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.H:
            return
        x0 = max(0, int(x0)); x1 = min(self.W - 1, int(x1))
        if x1 < x0:
            return
        start = (y * self.W + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        s = self.ss
        for y in range(int(y0 * s), int(y1 * s) + 1):
            self._span(y, x0 * s, x1 * s, color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.ss
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry if ry else 0.0
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
            self._span(y, cx - dx, cx + dx, color)

    def poly(self, pts, color):
        s = self.ss
        pts = [(x * s, y * s) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, nodes[i], nodes[i + 1], color)

    def line(self, p0, p1, width, color):
        (x0, y0), (x1, y1) = p0, p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.ellipse(x0, y0, width / 2.0, width / 2.0, color)
        self.ellipse(x1, y1, width / 2.0, width / 2.0, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, color)

    def curve(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], width, color)

    def downsample(self):
        s, Wd, Hd = self.ss, self.w, self.h
        out = bytearray(Wd * Hd * 3)
        src, sw, area = self.buf, self.W, s * s
        for y in range(Hd):
            for x in range(Wd):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * sw + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += src[i]; g += src[i + 1]; b += src[i + 2]
                o = (y * Wd + x) * 3
                out[o] = r // area; out[o + 1] = g // area; out[o + 2] = b // area
        return bytes(out)


def cubic(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n; u = 1.0 - t
        pts.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                    u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return pts


def arc_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx*math.cos(a0 + (a1-a0)*i/n),
             cy + ry*math.sin(a0 + (a1-a0)*i/n)) for i in range(n+1)]


def draw(c):
    # ---------- room ----------
    c.rect(0, 0, 1024, 575, WALL)
    c.rect(0, 540, 1024, 575, WALL_SHADE)
    c.rect(0, 575, 1024, 1024, FLOOR)
    for y in (655, 735, 820, 910):
        c.line((0, y), (1024, y), 5, FLOOR_DARK)
    for x, y in ((200, 575), (560, 655), (900, 575), (360, 735), (760, 820), (140, 910)):
        c.line((x, y), (x, y + 78), 5, FLOOR_DARK)
    c.poly([(60, 330), (280, 330), (560, 640), (150, 680)], (253, 242, 200))

    # window (left)
    c.rrect(48, 52, 292, 336, 14, BROWN_DARK)
    c.rrect(64, 68, 276, 320, 8, SKY)
    c.ellipse(128, 132, 40, 40, SUN)
    c.line((170, 68), (170, 320), 11, BROWN_DARK)
    c.line((64, 196), (276, 196), 11, BROWN_DARK)
    c.poly([(64, 320), (140, 238), (214, 320)], SAGE)
    c.poly([(164, 320), (228, 262), (276, 320)], SAGE_DARK)

    # cactus picture (centre top)
    c.rrect(430, 62, 556, 214, 10, BROWN_DARK)
    c.rrect(443, 75, 543, 201, 6, (253, 242, 200))
    c.ellipse(493, 201, 50, 10, TAN)
    c.line((493, 194), (493, 118), 27, GREEN)
    c.curve(cubic((493, 156), (462, 156), (460, 130), (460, 120)), 18, GREEN)
    c.curve(cubic((493, 170), (524, 170), (526, 144), (526, 134)), 18, GREEN)
    c.ellipse(493, 108, 9, 9, RED)

    # ---------- real sofa, centre-back, between the duelists ----------
    # legs + shadow first
    c.ellipse(512, 548, 190, 22, (196, 160, 118))
    for lx in (372, 632):
        c.poly([(lx, 512), (lx + 20, 512), (lx + 14, 552), (lx + 4, 552)], BROWN_DARK)
    # backrest with two cushions + seams
    c.rrect(348, 300, 676, 478, 34, INK)
    c.rrect(358, 310, 666, 468, 28, SAGE_DARK)
    c.rrect(374, 326, 502, 452, 24, SAGE)
    c.rrect(522, 326, 650, 452, 24, SAGE)
    c.rrect(386, 338, 490, 440, 20, SAGE_LIGHT)
    c.rrect(534, 338, 638, 440, 20, SAGE_LIGHT)
    for bx, by in ((438, 388), (586, 388)):          # cushion buttons
        c.ellipse(bx, by, 7, 7, SAGE_DARK)
    # seat cushions
    c.rrect(366, 440, 658, 516, 24, INK)
    c.rrect(376, 448, 648, 506, 20, SAGE_DARK)
    c.rrect(386, 452, 502, 500, 16, SAGE)
    c.rrect(522, 452, 638, 500, 16, SAGE)
    c.line((512, 452), (512, 500), 7, SAGE_DARK)
    # armrests (rounded, in front of backrest sides)
    for ax in (330, 640):
        c.rrect(ax, 384, ax + 58, 522, 26, INK)
        c.rrect(ax + 9, 393, ax + 49, 513, 20, SAGE_DARK)
        c.ellipse(ax + 29, 404, 20, 14, SAGE_LIGHT)
    # throw pillow
    c.poly([(560, 420), (622, 404), (640, 462), (578, 482)], INK)
    c.poly([(568, 424), (618, 410), (632, 458), (582, 474)], RED)
    c.ellipse(600, 442, 8, 8, RED_DARK)

    # plant in a pot ON THE FLOOR, far right, clear of the sock
    for ang, ln in ((-0.85, 84), (-0.42, 108), (0.0, 120), (0.42, 104), (0.85, 80)):
        tip = (952 + ln*math.sin(ang), 452 - ln*math.cos(ang))
        c.curve(cubic((952, 456), (952 + 26*math.sin(ang), 400), tip, tip, 16), 14, GREEN)
    c.ellipse(952, 580, 58, 13, (196, 160, 118))
    c.poly([(914, 452), (990, 452), (980, 576), (924, 576)], INK)
    c.poly([(922, 460), (982, 460), (974, 568), (930, 568)], RUG)
    c.rrect(906, 436, 998, 466, 8, INK)
    c.rrect(914, 443, 990, 460, 6, RUG_LIGHT)

    # ---------- rug arena ----------
    c.ellipse(512, 806, 500, 212, BROWN_DARK)
    c.ellipse(512, 802, 488, 202, RUG)
    c.ellipse(512, 802, 424, 162, RUG_CREAM)
    c.ellipse(512, 802, 408, 152, RUG_LIGHT)
    c.ellipse(512, 802, 308, 106, RUG)
    for i in range(30):
        a = i / 30.0 * 2 * math.pi
        c.ellipse(512 + 444*math.cos(a), 802 + 172*math.sin(a), 9, 6, RUG_CREAM)
    # ground shadows
    c.ellipse(258, 858, 252, 48, (168, 74, 50))
    c.ellipse(730, 866, 210, 42, (168, 74, 50))

    # tiny yarn tumbleweed, far back-centre of the rug, out of the duel line
    c.ellipse(512, 618, 40, 10, (168, 74, 50))
    c.ellipse(512, 588, 34, 31, BROWN_DARK)
    c.ellipse(512, 588, 29, 26, TAN)
    for p in (((490, 570), (510, 558), (532, 570), (536, 592)),
              ((536, 578), (516, 598), (496, 594), (488, 606)),
              ((498, 562), (494, 590), (508, 612), (528, 610))):
        c.curve(cubic(*p), 5, BROWN)
    c.curve(arc_pts(512, 588, 46, 40, 2.7, 3.6), 6, BROWN_DARK)
    c.curve(arc_pts(512, 588, 46, 40, 5.8, 6.6), 6, BROWN_DARK)

    # skid marks behind the vacuum: it is being dragged / straining
    c.curve(cubic((36, 856), (104, 840), (168, 842), (214, 858)), 11, BROWN_DARK)
    c.curve(cubic((44, 888), (112, 874), (176, 876), (222, 890)), 11, BROWN_DARK)
    # dust puffs kicked up behind it
    for cx, cy, r in ((58, 776, 40), (92, 728, 30), (40, 722, 24)):
        c.ellipse(cx, cy, r, r*0.82, TAN)
        c.ellipse(cx, cy - 4, r - 9, (r - 9)*0.82, DUST)

    # ================= ROBOT VACUUM (left, big) =================
    # side-brush fan at the rear-left: many thin curved bristles
    for i in range(9):
        a = math.radians(150 + i * 16)
        tip = (96 + 78*math.cos(a), 792 + 62*math.sin(a))
        mid = (96 + 44*math.cos(a - 0.35), 792 + 36*math.sin(a - 0.35))
        c.curve(cubic((96, 792), mid, tip, tip, 10), 8, INK)
        c.curve(cubic((96, 792), mid, tip, tip, 10), 4, YELLOW)
    # main disc body, nose tilted toward the sock
    c.ellipse(262, 706, 252, 152, INK)
    c.ellipse(262, 696, 240, 142, TEAL_DARK)
    c.ellipse(262, 730, 228, 112, TEAL)
    # top dome
    c.ellipse(256, 636, 206, 104, INK)
    c.ellipse(256, 630, 196, 96, CREAM)
    c.ellipse(256, 630, 162, 74, TEAL)
    c.ellipse(256, 626, 146, 64, TEAL_LIGHT)
    c.ellipse(182, 598, 66, 22, (198, 242, 236))
    # wheels / bumper hint at the base
    c.ellipse(150, 836, 40, 20, INK)
    c.ellipse(150, 832, 30, 14, TEAL_DARK)
    # face HIGH on the front band, glaring right at the sock
    for ex in (322, 420):
        c.ellipse(ex, 700, 36, 30, INK)
        c.ellipse(ex, 700, 29, 23, CREAM)
        c.ellipse(ex + 13, 702, 12, 15, INK)
        c.ellipse(ex + 17, 695, 4, 4, CREAM)
    c.line((278, 652), (354, 678), 17, INK)      # angry brows
    c.line((464, 652), (388, 678), 17, INK)
    # intake grille = gritted teeth, lower right, where the thread vanishes
    c.rrect(356, 758, 486, 822, 20, INK)
    c.rrect(366, 766, 476, 814, 14, (52, 44, 42))
    for gx in range(390, 470, 20):               # vertical grille bars
        c.line((gx, 772), (gx, 808), 8, (196, 204, 200))
    # strain shake arcs around the body
    c.curve(arc_pts(262, 706, 272, 168, 3.5, 4.1), 9, BROWN_DARK)
    c.curve(arc_pts(262, 706, 272, 168, 5.0, 5.5), 9, BROWN_DARK)
    # lidar turret + cowboy hat
    c.rrect(168, 530, 282, 600, 18, INK)
    c.rrect(179, 537, 271, 592, 13, TEAL_DARK)
    c.ellipse(225, 540, 47, 15, TEAL_LIGHT)
    c.ellipse(252, 564, 11, 11, RED)
    c.ellipse(225, 520, 122, 32, INK)
    c.ellipse(225, 514, 114, 27, BROWN)
    hat = (cubic((158, 512), (170, 430), (200, 410), (225, 424)) +
           cubic((225, 424), (250, 410), (280, 430), (292, 512)))
    c.poly(hat + [(158, 512)], INK)
    hat2 = (cubic((169, 508), (179, 438), (203, 422), (225, 434)) +
            cubic((225, 434), (247, 422), (271, 438), (281, 508)))
    c.poly(hat2 + [(169, 508)], BROWN)
    c.curve(cubic((171, 490), (225, 508), (279, 490), (281, 488)), 14, RED_DARK)

    # front side-brush fan, spinning at the sock-side corner:
    # a fan of many thin curved bristles, clearly not scissors
    hub = (468, 852)
    for i in range(9):
        a = math.radians(-38 + i * 13)
        tip = (hub[0] + 66*math.cos(a), hub[1] + 48*math.sin(a))
        mid = (hub[0] + 38*math.cos(a - 0.42), hub[1] + 28*math.sin(a - 0.42))
        c.curve(cubic(hub, mid, tip, tip, 10), 8, INK)
        c.curve(cubic(hub, mid, tip, tip, 10), 4, YELLOW)
    c.ellipse(hub[0], hub[1], 19, 19, INK)
    c.ellipse(hub[0], hub[1], 12, 12, TEAL_DARK)
    c.ellipse(hub[0], hub[1], 5, 5, YELLOW)
    c.curve(arc_pts(hub[0], hub[1], 78, 58, -0.7, -0.2), 6, BROWN_DARK)

    # ================= THE SOCK (right, big, leaning back) =================
    # Clear L: cuff + leg leaning away (top to the right), ankle bend,
    # long foot with a big toe pointing LEFT at the vacuum.
    outline = []
    outline += cubic((716, 238), (700, 400), (688, 560), (692, 668))   # front of leg
    outline += cubic((692, 668), (640, 692), (586, 716), (566, 756))   # ankle into foot top
    outline += cubic((566, 756), (552, 792), (566, 830), (612, 844))   # big toe round
    outline += cubic((612, 844), (710, 856), (820, 856), (868, 846))   # sole
    outline += cubic((868, 846), (896, 838), (900, 788), (888, 716))   # heel dug in
    outline += cubic((888, 716), (884, 560), (886, 400), (892, 238))   # back of leg
    outline += cubic((892, 238), (834, 214), (772, 214), (716, 238))   # cuff top
    c.poly(outline, INK)
    inner = []
    inner += cubic((732, 246), (716, 402), (705, 558), (709, 660))
    inner += cubic((709, 660), (658, 684), (604, 708), (584, 750))
    inner += cubic((584, 750), (572, 784), (584, 814), (620, 826))
    inner += cubic((620, 826), (712, 838), (814, 838), (858, 830))
    inner += cubic((858, 830), (880, 822), (882, 782), (872, 716))
    inner += cubic((872, 716), (868, 562), (870, 402), (876, 246))
    inner += cubic((876, 246), (828, 226), (780, 226), (732, 246))
    c.poly(inner, SOCK)
    # back-of-leg shading
    shade = (cubic((826, 250), (822, 460), (826, 660), (834, 828)) +
             cubic((834, 828), (856, 830), (874, 820), (876, 790)) +
             cubic((876, 790), (870, 560), (870, 402), (876, 246)) +
             cubic((876, 246), (858, 236), (840, 238), (826, 250)))
    c.poly(shade, SOCK_SHADE)
    # folded cuff band with ribs
    c.poly([(728, 252), (880, 252), (878, 322), (722, 322)], RED)
    c.poly([(730, 262), (878, 262), (877, 282), (726, 282)], RED_DARK)
    for rx in range(748, 872, 22):
        c.line((rx, 288), (rx - 3, 318), 6, RED_DARK)
    c.line((722, 322), (878, 322), 8, INK)
    # stripes below the cuff
    c.poly([(718, 344), (876, 344), (874, 378), (714, 378)], RED)
    c.poly([(712, 394), (874, 394), (873, 420), (710, 420)], RED)
    # cuff opening ellipse, chin high
    c.ellipse(804, 238, 92, 30, INK)
    c.ellipse(804, 236, 81, 23, RED_DARK)
    c.ellipse(804, 238, 60, 15, (112, 26, 28))
    # big red toe cap, fully visible, pointing at the vacuum
    toe = (cubic((584, 750), (572, 784), (584, 814), (620, 826)) +
           cubic((620, 826), (646, 828), (664, 822), (668, 800)) +
           cubic((668, 800), (664, 758), (636, 726), (606, 718)) +
           cubic((606, 718), (594, 728), (588, 736), (584, 750)))
    c.poly(toe, RED)
    c.curve(cubic((606, 718), (636, 726), (664, 758), (668, 800)), 9, RED_DARK)
    # heel cap dug into the rug
    heel = (cubic((800, 838), (846, 836), (878, 824), (880, 786)) +
            cubic((880, 786), (856, 764), (824, 758), (802, 776)) +
            cubic((802, 776), (792, 800), (794, 822), (800, 838)))
    c.poly(heel, RED)
    c.curve(cubic((802, 776), (824, 758), (856, 764), (880, 786)), 8, RED_DARK)
    # ankle wrinkles: dug in, resisting
    c.curve(cubic((712, 648), (766, 666), (826, 664), (868, 644)), 8, SOCK_SHADE)
    c.curve(cubic((714, 674), (768, 692), (824, 690), (866, 672)), 8, SOCK_SHADE)

    # arms LOW, hands on hips, far below the face
    for pts in (((716, 566), (648, 622), (712, 676)),
                ((868, 566), (936, 622), (866, 676))):
        c.curve([pts[0], pts[1]], 34, INK)
        c.curve([pts[1], pts[2]], 34, INK)
        c.curve([pts[0], pts[1]], 22, SOCK)
        c.curve([pts[1], pts[2]], 22, SOCK)
        c.ellipse(pts[2][0], pts[2][1], 17, 15, INK)
        c.ellipse(pts[2][0], pts[2][1], 11, 9, SOCK)

    # face: smug half-lidded squint back at the vacuum, no sweat
    for ex in (756, 836):
        c.ellipse(ex, 500, 30, 24, INK)
        c.ellipse(ex, 500, 24, 18, CREAM)
        c.ellipse(ex - 10, 503, 10, 12, INK)
        c.ellipse(ex - 13, 497, 3.5, 3.5, CREAM)
        c.poly([(ex - 24, 486), (ex + 24, 486), (ex + 24, 496), (ex - 24, 500)], SOCK_SHADE)
        c.line((ex - 24, 498), (ex + 24, 494), 6, INK)
    c.line((716, 458), (782, 480), 15, INK)      # brows slanting down-in
    c.line((876, 458), (810, 480), 15, INK)
    # smug smirk, one corner up
    c.curve(cubic((752, 552), (788, 570), (828, 566), (848, 542)), 12, INK)
    c.ellipse(848, 542, 7, 7, INK)
    # rosy cheek of effort-free confidence
    c.ellipse(722, 540, 16, 10, (246, 190, 170))

    # ---------- THE GAG: loose thread tug-of-war ----------
    # (rug fringe omitted: read as clutter at thumbnail size)
    # dust swirl being sucked along the thread into the grille
    for cx, cy, r in ((516, 742, 15), (540, 766, 11), (500, 788, 12),
                      (528, 816, 9), (488, 760, 8)):
        c.ellipse(cx, cy, r, r*0.75, DUST)
        c.ellipse(cx, cy, r*0.55, r*0.42, TAN)
    c.curve(arc_pts(514, 780, 44, 34, 2.9, 4.2), 7, TAN)
    c.curve(arc_pts(514, 780, 62, 48, 5.6, 6.7), 7, TAN)
    # the taut loose thread: toe tip -> intake grille, vibrating.
    # Thick, slightly bowed upward under tension, with ghost vibrations.
    # main strand runs INTO the grille so its full length reads
    thread = cubic((584, 780), (536, 766), (484, 774), (440, 788), 24)
    ghost1 = [(x, y - 12) for x, y in thread]
    ghost2 = [(x, y + 12) for x, y in thread]
    c.curve(ghost1, 4, (226, 152, 132))
    c.curve(ghost2, 4, (226, 152, 132))
    c.curve(thread, 12, INK)
    c.curve(thread, 7, RED)
    # second unravelled strand caught on the spinning side brush
    strand2 = cubic((592, 806), (548, 828), (508, 844), (472, 850), 20)
    c.curve(strand2, 10, INK)
    c.curve(strand2, 6, RED)
    # yarn twist dashes along the main thread
    for tx, ty in ((552, 772), (524, 773), (496, 778)):
        c.line((tx - 5, ty + 5), (tx + 5, ty - 5), 4, RED_DARK)
    # unravel knot where the thread leaves the toe
    c.ellipse(586, 786, 15, 15, INK)
    c.ellipse(586, 786, 10, 10, RED)
    c.curve(arc_pts(586, 786, 7, 7, 0.4, 4.4), 4, RED_DARK)
    # heel dust burst: dug in hard
    for cx, cy, r in ((892, 852, 20), (922, 836, 14), (866, 872, 13)):
        c.ellipse(cx, cy, r, r*0.7, DUST)
    # (tension ticks omitted: read as stray sticks over the rug)


def write_png(path, pixels, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    canvas = Canvas(W, H, SS)
    draw(canvas)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "."
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), canvas.downsample(), W, H)


if __name__ == "__main__":
    main()

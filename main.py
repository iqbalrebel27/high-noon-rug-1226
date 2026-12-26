#!/usr/bin/env python3
"""High Noon on the Rug - a wordless robot-vacuum vs. sock standoff.

Pure standard library. Renders a 1024x1024 PNG with a small custom
rasterizer (2x supersampling, box downsample) and a zlib/struct PNG writer.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor

# Palette
INK = (43, 32, 28)
WALL = (247, 232, 201)
WALL_SHADE = (238, 216, 178)
FLOOR = (201, 138, 82)
FLOOR_DARK = (172, 108, 60)
RUG = (196, 90, 60)
RUG_LIGHT = (222, 128, 84)
RUG_CREAM = (246, 214, 164)
TEAL = (24, 138, 140)
TEAL_DARK = (13, 92, 102)
TEAL_LIGHT = (94, 196, 190)
CREAM = (255, 248, 232)
SOCK = (252, 244, 224)
SOCK_SHADE = (232, 214, 182)
RED = (205, 52, 48)
RED_DARK = (160, 34, 36)
BROWN = (128, 78, 42)
BROWN_DARK = (92, 54, 30)
TAN = (222, 184, 120)
SAGE = (150, 168, 138)
SAGE_DARK = (118, 138, 108)
SKY = (190, 226, 232)
SUN = (255, 214, 96)
DUST = (244, 226, 196)


class Canvas:
    def __init__(self, w, h, ss):
        self.w, self.h, self.ss = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.H:
            return
        x0 = max(0, int(x0))
        x1 = min(self.W - 1, int(x1))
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
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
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

    def stroke_poly(self, pts, width, color, close=True):
        n = len(pts)
        rng = range(n) if close else range(n - 1)
        for i in rng:
            self.line(pts[i], pts[(i + 1) % n], width, color)

    def curve(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], width, color)

    def downsample(self):
        s, Wd, Hd = self.ss, self.w, self.h
        out = bytearray(Wd * Hd * 3)
        src = self.buf
        sw = self.W
        area = s * s
        for y in range(Hd):
            for x in range(Wd):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * sw + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                o = (y * Wd + x) * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return bytes(out)


def cubic(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def arc_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def draw(c):
    # ---- room: wall, window light, floor ----
    c.rect(0, 0, 1024, 640, WALL)
    c.rect(0, 600, 1024, 640, WALL_SHADE)
    c.rect(0, 640, 1024, 1024, FLOOR)
    for y in (700, 770, 845, 925):
        c.line((0, y), (1024, y), 5, FLOOR_DARK)
    for x, y in ((180, 640), (520, 700), (860, 640), (330, 770),
                 (700, 845), (120, 925), (560, 925), (940, 770)):
        c.line((x, y), (x, y + 62), 5, FLOOR_DARK)
    # sunlight shaft from the left window
    c.poly([(70, 360), (310, 360), (640, 700), (180, 760)], (252, 240, 198))
    # window
    c.rrect(56, 62, 316, 372, 14, BROWN_DARK)
    c.rrect(72, 78, 300, 356, 8, SKY)
    c.ellipse(140, 150, 44, 44, SUN)
    c.line((186, 78), (186, 356), 12, BROWN_DARK)
    c.line((72, 218), (300, 218), 12, BROWN_DARK)
    c.poly([(72, 356), (150, 268), (230, 356)], SAGE)
    c.poly([(180, 356), (248, 292), (300, 356)], SAGE_DARK)
    # framed cactus picture (western flavour, no words)
    c.rrect(452, 84, 592, 252, 10, BROWN_DARK)
    c.rrect(466, 98, 578, 238, 6, (252, 240, 198))
    c.ellipse(522, 238, 56, 12, TAN)
    c.line((522, 228), (522, 140), 30, (74, 140, 84))
    c.curve(cubic((522, 180), (488, 180), (486, 150), (486, 138)), 20, (74, 140, 84))
    c.curve(cubic((522, 196), (556, 196), (558, 168), (558, 156)), 20, (74, 140, 84))
    c.ellipse(522, 128, 10, 10, RED)
    # plant behind the sofa at far right, leaves peeking over the back
    for ang, ln in ((-0.9, 92), (-0.45, 116), (0.0, 128), (0.45, 110), (0.9, 88)):
        tip = (958 + ln * math.sin(ang), 268 - ln * math.cos(ang))
        c.curve(cubic((958, 272), (958 + 30 * math.sin(ang), 220), tip, tip, 16),
                15, (74, 140, 84))
    c.poly([(916, 268), (1000, 268), (986, 348), (930, 348)], RUG)
    c.rrect(908, 252, 1008, 282, 8, RUG_LIGHT)
    # sofa along the back, kept quiet
    c.rrect(640, 308, 1030, 520, 36, SAGE_DARK)
    c.rrect(656, 324, 1014, 470, 30, SAGE)
    c.line((836, 338), (836, 470), 8, SAGE_DARK)
    c.rrect(640, 440, 1030, 545, 28, SAGE_DARK)
    c.rrect(656, 452, 1014, 530, 22, SAGE)

    # ---- rug arena ----
    c.ellipse(512, 782, 478, 204, BROWN_DARK)
    c.ellipse(512, 778, 466, 194, RUG)
    c.ellipse(512, 778, 408, 158, RUG_CREAM)
    c.ellipse(512, 778, 392, 148, RUG_LIGHT)
    c.ellipse(512, 778, 300, 104, RUG)
    for i in range(28):
        a = i / 28.0 * 2 * math.pi
        x, y = 512 + 428 * math.cos(a), 778 + 168 * math.sin(a)
        c.ellipse(x, y, 9, 6, RUG_CREAM)
    # shadows
    c.ellipse(282, 800, 238, 52, (166, 72, 48))
    c.ellipse(762, 812, 168, 40, (166, 72, 48))
    # skid marks tucked at the vacuum's rear wheels: it braked hard
    c.curve(cubic((64, 806), (120, 792), (172, 794), (206, 808)), 10, BROWN_DARK)
    c.curve(cubic((72, 834), (128, 822), (180, 824), (214, 836)), 10, BROWN_DARK)

    # ---- dust puffs behind the vacuum ----
    for cx, cy, r in ((72, 726, 42), (104, 682, 32), (52, 676, 26), (128, 742, 28)):
        c.ellipse(cx, cy, r, r * 0.82, TAN)
        c.ellipse(cx, cy - 4, r - 9, (r - 9) * 0.82, DUST)

    # ================= ROBOT VACUUM (left) =================
    # left brush, smaller
    for tip in ((52, 690), (40, 726), (56, 760)):
        c.line((104, 726), tip, 17, INK)
    for tip in ((52, 690), (40, 726), (56, 760)):
        c.line((104, 726), tip, 9, (240, 190, 70))
    # body disc
    c.ellipse(282, 652, 228, 138, INK)
    c.ellipse(282, 644, 216, 128, TEAL_DARK)
    c.ellipse(282, 678, 206, 100, TEAL)
    c.ellipse(282, 596, 188, 98, INK)
    c.ellipse(282, 590, 178, 90, CREAM)
    c.ellipse(282, 590, 146, 68, TEAL)
    c.ellipse(282, 586, 132, 58, TEAL_LIGHT)
    c.ellipse(214, 556, 62, 22, (196, 240, 234))  # highlight
    # side brush "gun hand" hovering at its right flank, ready to draw
    for tip in ((572, 620), (592, 668), (574, 716)):
        c.line((476, 688), tip, 22, INK)
    for tip in ((572, 620), (592, 668), (574, 716)):
        c.line((476, 688), tip, 13, (240, 190, 70))
    c.ellipse(476, 688, 24, 24, INK)
    c.ellipse(476, 688, 16, 16, TEAL_DARK)
    c.ellipse(476, 688, 7, 7, (240, 190, 70))
    # front bumper buttons
    for x in (150, 196):
        c.ellipse(x, 726, 13, 9, TEAL_DARK)
    # face on the front band, glaring right
    for ex in (330, 414):
        c.ellipse(ex, 696, 31, 24, INK)
        c.ellipse(ex, 696, 25, 18, CREAM)
        c.ellipse(ex + 11, 698, 10, 12, INK)      # pupil locked on the sock
        c.ellipse(ex + 14, 692, 3.5, 3.5, CREAM)
    c.line((296, 656), (358, 676), 15, INK)        # angry brows
    c.line((448, 656), (386, 676), 15, INK)
    c.line((338, 742), (408, 742), 11, INK)        # flat, determined mouth
    # lidar turret
    c.rrect(196, 512, 300, 574, 16, INK)
    c.rrect(206, 518, 290, 566, 12, TEAL_DARK)
    c.ellipse(248, 520, 44, 15, TEAL_LIGHT)
    c.ellipse(272, 544, 10, 10, RED)
    # tiny cowboy hat on the turret
    c.ellipse(248, 500, 112, 30, INK)
    c.ellipse(248, 494, 104, 26, BROWN)
    hat = (cubic((186, 492), (196, 420), (224, 402), (248, 414)) +
           cubic((248, 414), (272, 402), (300, 420), (310, 492)))
    c.poly(hat + [(186, 492)], INK)
    hat2 = (cubic((196, 488), (204, 428), (228, 412), (248, 424)) +
            cubic((248, 424), (268, 412), (292, 428), (300, 488)))
    c.poly(hat2 + [(196, 488)], BROWN)
    c.curve(cubic((198, 472), (248, 488), (298, 472), (300, 470)), 13, RED_DARK)

    # ================= THE SOCK (right) =================
    outline = []
    outline += cubic((682, 362), (676, 500), (680, 600), (688, 668))
    outline += cubic((688, 668), (652, 688), (622, 706), (618, 742))
    outline += cubic((618, 742), (616, 786), (656, 806), (716, 806))
    outline += cubic((716, 806), (800, 806), (856, 800), (858, 752))
    outline += cubic((858, 752), (860, 640), (852, 470), (846, 362))
    outline += cubic((846, 362), (790, 338), (738, 338), (682, 362))
    c.poly(outline, INK)
    inner = []
    inner += cubic((696, 368), (690, 500), (694, 596), (702, 660))
    inner += cubic((702, 660), (668, 682), (638, 702), (634, 740))
    inner += cubic((634, 740), (634, 776), (668, 790), (718, 790))
    inner += cubic((718, 790), (792, 790), (842, 784), (843, 750))
    inner += cubic((843, 750), (845, 640), (838, 474), (832, 368))
    inner += cubic((832, 368), (788, 348), (740, 348), (696, 368))
    c.poly(inner, SOCK)
    # shading down the back of the leg
    shade = (cubic((800, 372), (806, 540), (812, 700), (814, 786)) +
             cubic((814, 786), (834, 782), (843, 770), (843, 748)) +
             cubic((843, 748), (845, 640), (838, 474), (832, 368)) +
             cubic((832, 368), (822, 362), (810, 364), (800, 372)))
    c.poly(shade, SOCK_SHADE)
    # cuff stripes
    c.poly([(692, 404), (836, 404), (838, 442), (692, 442)], RED)
    c.poly([(691, 458), (839, 458), (840, 486), (692, 486)], RED)
    # toe cap, planted like a boot pointing at the vacuum
    toe = (cubic((634, 740), (634, 776), (668, 790), (716, 790)) +
           cubic((716, 790), (700, 748), (672, 716), (646, 712)) +
           cubic((646, 712), (636, 720), (634, 728), (634, 740)))
    c.poly(toe, RED)
    c.curve(cubic((646, 712), (672, 716), (700, 748), (716, 790)), 9, RED_DARK)
    # heel patch
    c.ellipse(828, 742, 20, 34, SOCK_SHADE)
    # cuff opening, chin held high
    c.ellipse(764, 362, 88, 30, INK)
    c.ellipse(764, 360, 78, 23, RED_DARK)
    c.ellipse(764, 362, 58, 15, (110, 26, 28))
    # folded "arms": elbows out, hands on hips, full of attitude
    for pts in (((694, 600), (640, 646), (700, 686)),
                ((842, 600), (896, 646), (836, 686))):
        c.curve(list(pts), 30, INK)
        c.curve(list(pts), 19, SOCK)
        c.ellipse(pts[2][0], pts[2][1], 15, 13, INK)
        c.ellipse(pts[2][0], pts[2][1], 9, 7, SOCK)
    # ankle wrinkles: this sock has dug in
    c.curve(cubic((700, 668), (748, 684), (800, 684), (840, 664)), 8, SOCK_SHADE)
    c.curve(cubic((706, 692), (752, 706), (798, 706), (838, 690)), 8, SOCK_SHADE)
    # face: narrowed eyes glaring back left, smug smirk
    for ex in (722, 796):
        c.ellipse(ex, 548, 27, 20, INK)
        c.ellipse(ex, 548, 21, 14, CREAM)
        c.ellipse(ex - 9, 550, 9, 11, INK)
        c.ellipse(ex - 12, 544, 3.5, 3.5, CREAM)
    c.line((690, 512), (750, 532), 14, INK)        # brows slanting down-in
    c.line((828, 512), (768, 532), 14, INK)
    c.curve(cubic((724, 606), (752, 622), (788, 620), (806, 600)), 11, INK)
    # one brave sweat drop
    drop = cubic((676, 492), (656, 524), (660, 548), (676, 552)) + \
        cubic((676, 552), (692, 548), (696, 524), (676, 492))
    c.poly(drop, INK)
    drop2 = cubic((676, 502), (664, 524), (666, 540), (676, 543)) + \
        cubic((676, 543), (686, 540), (688, 524), (676, 502))
    c.poly(drop2, SKY)

    # ---- tumbleweed yarn ball rolling between them ----
    c.ellipse(574, 800, 58, 14, (166, 72, 48))
    for cx, cy, r in ((574, 738, 56), (540, 716, 30), (608, 718, 30),
                      (544, 760, 30), (606, 760, 30)):
        c.ellipse(cx, cy, r + 5, (r + 5) * 0.92, BROWN_DARK)
    for cx, cy, r in ((574, 738, 56), (540, 716, 30), (608, 718, 30),
                      (544, 760, 30), (606, 760, 30)):
        c.ellipse(cx, cy, r, r * 0.92, TAN)
    # tangled yarn strands, deliberately irregular (not spokes)
    for p0, p1, p2, p3 in (
            ((530, 712), (566, 690), (606, 706), (622, 744)),
            ((622, 716), (592, 752), (556, 748), (528, 772)),
            ((548, 692), (540, 736), (566, 776), (606, 784)),
            ((606, 696), (626, 734), (604, 772), (562, 788)),
            ((524, 742), (560, 720), (596, 758), (624, 736)),
            ((556, 706), (588, 726), (560, 756), (592, 778))):
        c.curve(cubic(p0, p1, p2, p3), 7, BROWN)
    c.curve(cubic((622, 776), (654, 792), (676, 782), (692, 798)), 7, BROWN)
    # motion arcs: it is still rolling
    c.curve(arc_pts(574, 738, 74, 66, 2.6, 3.6), 8, BROWN_DARK)
    c.curve(arc_pts(574, 738, 74, 66, 5.7, 6.6), 8, BROWN_DARK)
    # dust at the sock's toe
    for cx, cy, r in ((612, 806, 18), (644, 820, 13)):
        c.ellipse(cx, cy, r, r * 0.7, DUST)
    # tension ticks in the air between the glares
    for x, y, dx, dy in ((522, 512, 28, -16), (540, 566, 32, 0), (522, 620, 28, 16)):
        c.line((x, y), (x + dx, y + dy), 10, BROWN_DARK)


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

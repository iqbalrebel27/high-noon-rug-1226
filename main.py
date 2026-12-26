#!/usr/bin/env python3
"""High Noon on the Rug - wordless western standoff: robot vacuum vs. sock.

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
WALL_SHADE = (238, 216, 178)
FLOOR = (205, 144, 88)
FLOOR_DARK = (176, 112, 62)
RUG = (198, 92, 62)
RUG_LIGHT = (226, 132, 86)
RUG_CREAM = (248, 218, 168)
RUG_SHADE = (166, 72, 48)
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
SUN = (255, 216, 98)
BEAM = (253, 242, 200)
DUST = (246, 228, 198)
YELLOW = (242, 194, 72)
BLUE = (96, 186, 232)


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


def rot_ellipse_pts(cx, cy, rx, ry, ang, n=48):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(n):
        t = i / n * 2 * math.pi
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


def draw(c):
    # ---------- minimal room: plain wall, noon sun, one beam ----------
    c.rect(0, 0, 1024, 692, WALL)
    c.rect(0, 692, 1024, 1024, FLOOR)
    c.rect(0, 668, 1024, 692, WALL_SHADE)
    c.line((0, 692), (1024, 692), 6, FLOOR_DARK)
    for y in (790, 890, 975):
        c.line((0, y), (1024, y), 4, FLOOR_DARK)
    # sun high at centre: it is high noon
    for i in range(8):
        a = i / 8.0 * 2 * math.pi + 0.2
        c.line((512 + 82*math.cos(a), 148 + 82*math.sin(a)),
               (512 + 112*math.cos(a), 148 + 112*math.sin(a)), 13, YELLOW)
    c.ellipse(512, 148, 70, 70, INK)
    c.ellipse(512, 148, 62, 62, SUN)
    c.ellipse(490, 126, 20, 14, (255, 236, 160))
    # single sunbeam falling on the empty ground between the duelists
    c.poly([(452, 205), (572, 205), (706, 790), (318, 790)], BEAM)

    # ---------- rug arena ----------
    c.ellipse(512, 842, 494, 170, BROWN_DARK)
    c.ellipse(512, 838, 482, 160, RUG)
    c.ellipse(512, 838, 404, 124, RUG_CREAM)
    c.ellipse(512, 838, 388, 116, RUG_LIGHT)
    c.ellipse(512, 838, 286, 82, RUG)
    # long dramatic shadows stretching toward the viewer
    c.poly([(140, 854), (380, 854), (462, 944), (222, 952)], (186, 92, 60))
    c.poly([(662, 860), (840, 860), (898, 936), (726, 942)], (186, 92, 60))
    c.ellipse(232, 856, 216, 30, RUG_SHADE)
    c.ellipse(756, 862, 150, 24, RUG_SHADE)

    # skid marks + dust behind the vacuum: it charged in, then froze
    c.curve(cubic((18, 862), (86, 848), (150, 850), (196, 866)), 10, BROWN_DARK)
    c.curve(cubic((26, 894), (94, 882), (156, 884), (202, 898)), 10, BROWN_DARK)
    for cx, cy, r in ((52, 800, 34), (84, 758, 24), (34, 752, 18)):
        c.ellipse(cx, cy, r, r*0.8, TAN)
        c.ellipse(cx, cy - 3, r - 8, (r - 8)*0.8, DUST)

    # ================= ROBOT VACUUM (left, tense) =================
    # rear side-brush fan, low at the back corner
    for i in range(7):
        a = math.radians(140 + i * 18)
        tip = (78 + 66*math.cos(a), 818 + 52*math.sin(a))
        mid = (78 + 38*math.cos(a - 0.35), 818 + 30*math.sin(a - 0.35))
        c.curve(cubic((78, 818), mid, tip, tip, 10), 8, INK)
        c.curve(cubic((78, 818), mid, tip, tip, 10), 4, YELLOW)
    # big round disc body, leaning toward the sock
    c.ellipse(232, 708, 220, 148, INK)
    c.ellipse(232, 698, 208, 138, TEAL_DARK)
    c.ellipse(232, 728, 196, 110, TEAL)
    # dome shifted right: body weight thrown forward, holding back
    c.ellipse(244, 626, 186, 100, INK)
    c.ellipse(244, 620, 177, 93, TEAL)
    c.ellipse(244, 614, 150, 74, TEAL_LIGHT)
    # top panel ring + power button: unmistakably a robot vacuum lid
    c.curve(arc_pts(218, 612, 104, 48, 0, 2 * math.pi), 7, TEAL_DARK)
    c.ellipse(218, 612, 26, 15, INK)
    c.ellipse(218, 610, 19, 10, CREAM)
    c.ellipse(218, 610, 7, 5, RED)
    c.ellipse(150, 584, 44, 14, (198, 242, 236))
    # bumper seam sweeping across the front of the disc
    c.curve(arc_pts(232, 712, 204, 128, 0.25, 2.9), 8, TEAL_DARK)
    # wheels tucked under the disc
    c.ellipse(138, 848, 36, 16, INK)
    c.ellipse(344, 852, 33, 15, INK)
    # gritted intake grille low on the front bumper, facing the sock
    c.rrect(296, 742, 408, 796, 16, INK)
    c.rrect(304, 749, 400, 789, 11, (52, 44, 42))
    for gx in range(322, 396, 19):
        c.line((gx, 755), (gx, 783), 7, (196, 204, 200))
    # eyes locked RIGHT on the sock, on the shared eye-line y=600
    for ex in (318, 390):
        c.ellipse(ex, 600, 32, 28, INK)
        c.ellipse(ex, 600, 25, 21, CREAM)
        c.ellipse(ex + 14, 602, 11, 14, INK)
        c.ellipse(ex + 18, 595, 4, 4, CREAM)
    c.line((290, 556), (350, 578), 17, INK)      # brows slammed down-in
    c.line((420, 556), (362, 578), 17, INK)
    # cowboy hat, tilted low over the brow
    c.poly(rot_ellipse_pts(198, 522, 152, 36, -0.10), INK)
    c.poly(rot_ellipse_pts(198, 518, 143, 30, -0.10), BROWN)
    hat = (cubic((122, 516), (132, 434), (164, 408), (198, 422)) +
           cubic((198, 422), (232, 408), (264, 434), (274, 516)))
    c.poly(hat + [(122, 516)], INK)
    hat2 = (cubic((133, 512), (142, 442), (167, 422), (198, 434)) +
            cubic((198, 434), (229, 422), (254, 442), (263, 512)))
    c.poly(hat2 + [(133, 512)], BROWN)
    c.curve(cubic((135, 490), (198, 508), (261, 490), (263, 488)), 15, RED_DARK)
    # sweat: the vacuum is nervous, the sock is not
    for sx, sy, r in ((448, 528, 15), (478, 584, 12)):
        c.poly([(sx - r, sy + r), (sx, sy - r - 14), (sx + r, sy + r)], INK)
        c.ellipse(sx, sy + r, r + 3, r + 5, INK)
        c.poly([(sx - r + 4, sy + r), (sx, sy - r - 6), (sx + r - 4, sy + r)], BLUE)
        c.ellipse(sx, sy + r, r - 1, r + 1, BLUE)
        c.ellipse(sx - 4, sy + r - 3, 3.5, 5, CREAM)
    # front side-brush raised like a hand hovering over a holster,
    # held high and clear of the grille so it reads as a brush, not a gun
    c.curve(cubic((408, 700), (440, 692), (456, 684), (462, 674)), 32, INK)
    c.curve(cubic((408, 700), (440, 692), (456, 684), (462, 674)), 20, TEAL_DARK)
    hub = (466, 668)
    for i in range(9):
        a = math.radians(-92 + i * 16)
        tip = (hub[0] + 62*math.cos(a), hub[1] + 62*math.sin(a))
        mid = (hub[0] + 36*math.cos(a - 0.4), hub[1] + 36*math.sin(a - 0.4))
        c.curve(cubic(hub, mid, tip, tip, 10), 8, INK)
        c.curve(cubic(hub, mid, tip, tip, 10), 4, YELLOW)
    c.ellipse(hub[0], hub[1], 18, 18, INK)
    c.ellipse(hub[0], hub[1], 11, 11, TEAL_DARK)
    c.ellipse(hub[0], hub[1], 5, 5, YELLOW)
    # tremble arc behind the body only: barely holding still
    c.curve(arc_pts(232, 700, 242, 164, 3.4, 4.05), 9, BROWN_DARK)

    # ================= THE SOCK (right, relaxed, winning) =================
    # one sock, sane size, clear L: leg up, foot pointing LEFT at the vacuum
    outline = []
    outline += cubic((712, 362), (702, 500), (700, 630), (704, 706))
    outline += cubic((704, 706), (644, 728), (596, 752), (578, 786))
    outline += cubic((578, 786), (566, 820), (588, 850), (640, 856))
    outline += cubic((640, 856), (742, 862), (820, 860), (852, 850))
    outline += cubic((852, 850), (868, 838), (866, 790), (858, 735))
    outline += cubic((858, 735), (856, 600), (856, 470), (852, 362))
    outline += cubic((852, 362), (805, 344), (758, 344), (712, 362))
    c.poly(outline, INK)
    inner = []
    inner += cubic((726, 370), (717, 502), (715, 630), (718, 700))
    inner += cubic((718, 700), (662, 720), (618, 744), (600, 780))
    inner += cubic((600, 780), (592, 812), (608, 838), (648, 843))
    inner += cubic((648, 843), (740, 849), (812, 847), (840, 839))
    inner += cubic((840, 839), (852, 830), (851, 788), (844, 733))
    inner += cubic((844, 733), (842, 600), (842, 472), (839, 370))
    inner += cubic((839, 370), (800, 357), (762, 357), (726, 370))
    c.poly(inner, SOCK)
    # soft shading down the back of the leg
    shade = (cubic((806, 372), (804, 560), (806, 720), (812, 842)) +
             cubic((812, 842), (830, 841), (843, 833), (844, 800)) +
             cubic((844, 800), (842, 600), (842, 472), (839, 370)) +
             cubic((839, 370), (826, 364), (814, 366), (806, 372)))
    c.poly(shade, SOCK_SHADE)
    # folded red cuff with ribs + opening, chin high
    c.poly([(712, 368), (852, 368), (851, 440), (708, 440)], RED)
    c.poly([(714, 378), (850, 378), (850, 398), (712, 398)], RED_DARK)
    for rx in range(732, 846, 21):
        c.line((rx, 406), (rx - 2, 434), 6, RED_DARK)
    c.line((708, 440), (851, 440), 8, INK)
    c.ellipse(782, 360, 76, 25, INK)
    c.ellipse(782, 358, 66, 19, RED_DARK)
    c.ellipse(782, 360, 47, 12, (112, 26, 28))
    # stripes under the cuff
    c.poly([(706, 460), (853, 460), (853, 488), (705, 488)], RED)
    c.poly([(704, 502), (853, 502), (853, 524), (704, 524)], RED)
    # red toe cap aimed at the vacuum + red heel planted behind
    toe = (cubic((600, 780), (592, 812), (608, 838), (648, 843)) +
           cubic((648, 843), (672, 844), (684, 834), (682, 808)) +
           cubic((682, 808), (676, 772), (646, 746), (620, 742)) +
           cubic((620, 742), (610, 754), (604, 766), (600, 780)))
    c.poly(toe, RED)
    c.curve(cubic((620, 742), (646, 746), (676, 772), (682, 808)), 9, RED_DARK)
    heel = (cubic((788, 846), (828, 845), (850, 836), (851, 800)) +
            cubic((851, 800), (830, 780), (802, 776), (786, 792)) +
            cubic((786, 792), (778, 816), (780, 834), (788, 846)))
    c.poly(heel, RED)
    c.curve(cubic((786, 792), (802, 776), (830, 780), (851, 800)), 8, RED_DARK)
    # ankle wrinkle: weight settled, going nowhere
    c.curve(cubic((718, 700), (764, 716), (812, 714), (844, 698)), 8, SOCK_SHADE)
    # arms akimbo, hands on hips: total confidence
    for pts in (((708, 640), (634, 692), (700, 732)),
                ((852, 640), (924, 692), (856, 732))):
        c.curve([pts[0], pts[1]], 32, INK)
        c.curve([pts[1], pts[2]], 32, INK)
        c.curve([pts[0], pts[1]], 20, SOCK)
        c.curve([pts[1], pts[2]], 20, SOCK)
        c.ellipse(pts[2][0], pts[2][1], 16, 14, INK)
        c.ellipse(pts[2][0], pts[2][1], 10, 8, SOCK)
    # face on the same eye-line y=600, staring LEFT back at the vacuum
    for ex in (742, 810):
        c.ellipse(ex, 600, 29, 25, INK)
        c.ellipse(ex, 600, 23, 19, CREAM)
        c.ellipse(ex - 12, 602, 10, 13, INK)
        c.ellipse(ex - 15, 595, 3.5, 3.5, CREAM)
        # heavy relaxed lids: half-lidded, unbothered
        c.poly([(ex - 23, 586), (ex + 23, 586), (ex + 23, 595), (ex - 23, 599)], SOCK_SHADE)
        c.line((ex - 23, 597), (ex + 23, 593), 6, INK)
    c.line((708, 556), (770, 570), 15, INK)      # brows slanting down-in
    c.line((844, 556), (782, 570), 15, INK)
    # smug smirk, one corner kicked up
    c.curve(cubic((748, 652), (784, 668), (818, 662), (836, 638)), 12, INK)
    c.ellipse(836, 638, 7, 7, INK)
    c.ellipse(724, 634, 14, 9, (246, 190, 170))
    # toe tapping impatiently: motion arcs + a puff of dust
    c.curve(arc_pts(580, 800, 38, 34, 2.55, 3.65), 7, BROWN_DARK)
    c.curve(arc_pts(580, 800, 56, 50, 2.7, 3.5), 7, BROWN_DARK)
    c.ellipse(566, 858, 26, 10, DUST)
    c.ellipse(640, 866, 18, 8, DUST)

    # ---------- lint tumbleweed rolling through the empty middle ----------
    c.ellipse(524, 858, 46, 11, RUG_SHADE)
    c.ellipse(524, 816, 44, 42, INK)
    c.ellipse(524, 816, 38, 36, TAN)
    for p in (((500, 796), (522, 784), (546, 796), (550, 820)),
              ((550, 806), (528, 828), (506, 824), (498, 836)),
              ((510, 788), (504, 818), (518, 842), (540, 838)),
              ((496, 812), (518, 800), (540, 812), (552, 830)),
              ((516, 782), (512, 806), (524, 830), (544, 846))):
        c.curve(cubic(*p), 5, BROWN)
    # one loose lint strand trailing behind the rolling ball
    c.curve(cubic((492, 838), (474, 846), (464, 856), (466, 868)), 5, TAN)
    c.curve(arc_pts(524, 816, 58, 52, 2.75, 3.55), 6, BROWN_DARK)
    c.curve(arc_pts(524, 816, 58, 52, 5.85, 6.55), 6, BROWN_DARK)
    for cx, cy, r in ((462, 848, 16), (438, 862, 11)):
        c.ellipse(cx, cy, r, r*0.65, DUST)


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

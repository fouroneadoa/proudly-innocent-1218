#!/usr/bin/env python3
"""Proudly Innocent: a golden retriever denies the exploded sofa cushion.

Paper-cut editorial cartoon, drawn entirely in code with the Python
standard library only. Rendered at 2x supersampling, box-downsampled
to 1024x1024, encoded as PNG by hand (zlib + struct). No text at all:
the joke is the torn cushion fabric worn as a cape and the fluff beard
under a chin held very, very high.
"""
import math
import os
import struct
import zlib

SS = 2
OUT = 1024
W = OUT * SS
H = OUT * SS


def hx(s):
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, col, alpha=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i0 = (y * W + x0) * 3
        i1 = (y * W + x1) * 3 + 3
        if alpha >= 0.999:
            self.px[i0:i1] = bytes(col) * (x1 - x0 + 1)
        else:
            inv = 1.0 - alpha
            r, g, b = col
            px = self.px
            for i in range(i0, i1, 3):
                px[i] = int(px[i] * inv + r * alpha)
                px[i + 1] = int(px[i + 1] * inv + g * alpha)
                px[i + 2] = int(px[i + 2] * inv + b * alpha)

    def rect(self, x, y, w, h, col, alpha=1.0):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS, col, alpha)

    def poly(self, pts, col, alpha=1.0):
        """Scanline polygon fill. pts in 1024-space."""
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0 = max(0, int(min(ys)))
        y1 = min(H - 1, int(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, yy1 = p[i]
                x2, yy2 = p[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    nodes.append(x1 + (yc - yy1) / (yy2 - yy1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0, rot=0.0, n=48):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(n):
            t = 2 * math.pi * i / n
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, col, alpha)

    def circle(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, alpha)

    def line(self, pts, width, col, alpha=1.0):
        """Thick polyline: stamp circles along each segment."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(1.0, r * 0.6)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=1.0, rot=0.0):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        steps = 40
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.line(pts, width, col, alpha)


def bez(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def curve(segments):
    """segments: list of (p1,p2,p3) continuing from previous end; first
    segment is (p0,p1,p2,p3). Returns one smooth point list."""
    pts = []
    for seg in segments:
        if len(seg) == 4:
            pts += bez(*seg)
        else:
            pts += bez(pts[-1], *seg)[1:]
    return pts


def rng(seed):
    """Deterministic LCG so every run paints the identical picture."""
    state = [seed & 0x7FFFFFFF]

    def nxt():
        state[0] = (state[0] * 1103515245 + 12345) & 0x7FFFFFFF
        return state[0] / 0x7FFFFFFF

    return nxt


def downsample(cv):
    """2x box downsample to 1024x1024 with a whisper of paper grain."""
    src = cv.px
    out = bytearray(OUT * OUT * 3)
    stride = W * 3
    for y in range(OUT):
        row = y * 2 * stride
        orow = y * OUT * 3
        for x in range(OUT):
            i = row + x * 6
            o = orow + x * 3
            # deterministic grain, amplitude +-5, same every run
            h = ((x//2) * 374761393 + (y//2) * 668265263) & 0xFFFFFFFF
            h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
            g = ((h >> 24) & 0xFF) % 7 - 3
            for c in range(3):
                v = (src[i + c] + src[i + 3 + c] + src[i + stride + c]
                     + src[i + stride + 3 + c]) // 4 + g
                out[o + c] = 0 if v < 0 else 255 if v > 255 else v
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = OUT * 3
    for y in range(OUT):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(
            ">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def draw_scene(cv):
    # ---- palette: golden-afternoon paper-cut world ---------------------
    wall_l, wall_r = hx("#4A7A80"), hx("#2C4A52")
    floor_l, floor_d = hx("#9A6A42"), hx("#6E4729")
    burg, burg_d, burg_l = hx("#8E3B46"), hx("#6E2A35"), hx("#A84E5A")
    gold, gold_d, gold_l = hx("#E8A94C"), hx("#C97F2E"), hx("#F4C06A")
    cream, cream_d, white = hx("#F7ECD2"), hx("#E3D2AC"), hx("#FFF9EA")
    ink = hx("#3A2418")
    shadow = hx("#1E363C")
    rand = rng(1218)

    def fluff(cx, cy, rx, ry, n=26, rmin=14, rmax=40, alpha=1.0):
        """A cluster of overlapping cream puffs: exploded cushion stuffing."""
        cv.ellipse(cx, cy + ry * 0.25, rx, ry * 0.8, cream_d, alpha)
        for _ in range(n):
            a = rand() * 2 * math.pi
            d = math.sqrt(rand())
            x = cx + math.cos(a) * rx * d
            y = cy + math.sin(a) * ry * d
            r = rmin + rand() * (rmax - rmin)
            tone = cream if rand() < 0.62 else (white if y < cy and rand() < 0.5 else cream_d)
            cv.circle(x, y, r, tone, alpha)
        for _ in range(n // 3):  # bright top puffs catch the window light
            x = cx + (rand() * 2 - 1) * rx * 0.8
            y = cy - ry * (0.3 + rand() * 0.6)
            cv.circle(x, y, rmin + rand() * (rmax - rmin) * 0.7, white, alpha)

    def drop(pts, dx=14, dy=12, alpha=0.28):
        cv.poly([(x + dx, y + dy) for x, y in pts], shadow, alpha)

    # ---- room: wall lit from the left, warm plank floor ----------------
    for i in range(128):
        cv.rect(i * 8, 0, 8, 724, mix(wall_l, wall_r, i / 127))
    for i in range(40):  # wall darkens toward the skirting
        cv.rect(0, 560 + i * 4, 1024, 4, shadow, 0.012 * i)
    cv.rect(0, 712, 1024, 14, hx("#223E45"))
    for i in range(76):
        cv.rect(0, 726 + i * 4, 1024, 4, mix(floor_l, floor_d, i / 75))
    for k in range(9):  # perspective plank seams fanning to the right
        x_top = 60 + k * 115
        cv.line([(x_top, 728), (x_top - 190 + k * 46, 1024)], 3, floor_d, 0.55)
    for y in (792, 868, 952):
        cv.line([(0, y), (1024, y)], 3, floor_d, 0.35)

    # ---- window at left + a slanted shaft of afternoon sun -------------
    beam = [(238, 120), (238, 430), (760, 900), (430, 900)]
    cv.poly(beam, hx("#FFD98A"), 0.13)
    cv.poly([(238, 180), (238, 380), (640, 880), (470, 880)], hx("#FFE7AE"), 0.12)
    drop([(46, 84), (244, 84), (244, 446), (46, 446)], 16, 14, 0.3)
    cv.rect(42, 80, 204, 370, hx("#5A3D28"))
    cv.rect(58, 96, 172, 338, hx("#F6C877"))
    cv.rect(58, 96, 172, 150, hx("#FBD894"))
    cv.circle(120, 180, 34, hx("#FFF3C4"))
    cv.poly([(58, 434), (58, 372), (130, 340), (230, 386), (230, 434)],
            hx("#E8A86B"), 0.85)                        # distant hills
    cv.poly([(58, 434), (58, 398), (150, 372), (230, 410), (230, 434)],
            hx("#D98F52"), 0.85)
    cv.rect(136, 96, 14, 338, hx("#5A3D28"))
    cv.rect(58, 252, 172, 14, hx("#5A3D28"))
    cv.rect(30, 446, 228, 16, hx("#6E4A30"))

    # ---- tilted portrait: the same dog, halo slipped sideways ----------
    pcx, pcy, ang = 425, 178, -0.14
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(x, y):
        return (pcx + x * ca - y * sa, pcy + x * sa + y * ca)

    frame = [rot(-108, -80), rot(108, -80), rot(108, 80), rot(-108, 80)]
    drop(frame, 16, 14, 0.32)
    cv.poly(frame, hx("#5A3D28"))
    cv.poly([rot(-92, -64), rot(92, -64), rot(92, 64), rot(-92, 64)], hx("#F2E3C2"))
    hx_, hy_ = rot(-6, 12)
    cv.circle(hx_, hy_, 40, gold)                       # portrait head
    ex, ey = rot(28, 16)
    cv.ellipse(ex, ey, 15, 30, gold_d, rot=ang + 0.2)   # ear
    mx, my = rot(-40, 26)
    cv.ellipse(mx, my, 24, 16, cream, rot=ang)          # muzzle
    nx, ny = rot(-60, 20)
    cv.circle(nx, ny, 8, ink)                           # nose
    cv.arc(hx_ - 12, hy_ - 8, 11, 7, math.pi, 2 * math.pi, 4, ink)
    cv.arc(hx_ + 8, hy_ - 46, 34, 11, 0, 2 * math.pi, 6, hx("#E9B93C"),
           rot=ang - 0.35)                              # the slipped halo

    # ---- the victim: burgundy sofa, cushion torn clean in two ----------
    cv.ellipse(300, 828, 285, 44, shadow, 0.38)         # long shadow, right
    back = curve([((70, 660), (58, 470), (95, 432), (170, 430)),
                  ((300, 428), (420, 430), (458, 462)),
                  ((468, 540), (466, 620), (462, 660)),
                  ((330, 672), (180, 672), (70, 660))])
    drop(back, 16, 12, 0.3)
    cv.poly(back, burg_d)
    for x in (185, 300, 408):                           # backrest seams
        cv.line([(x, 448), (x - 4, 648)], 5, burg, 0.8)
    for x in (128, 242, 354):
        for y in (505, 585):
            cv.circle(x, y, 7, hx("#55202A"))           # buttons
    cv.rect(96, 648, 376, 142, burg)                    # seat base
    cv.line([(96, 660), (472, 660)], 6, burg_l, 0.9)   # piping
    arm = curve([((38, 792), (30, 600), (44, 548), (92, 542)),
                 ((140, 546), (150, 590), (148, 680)),
                 ((146, 750), (140, 792), (110, 796)),
                 ((75, 798), (46, 796), (38, 792))])
    drop(arm, 14, 10, 0.3)
    cv.poly(arm, burg)
    cv.ellipse(92, 556, 54, 24, burg_l)
    # torn cushion: two jagged halves, dark guts and springs between
    left_half = [(150, 612), (262, 600), (292, 632), (262, 652), (296, 678),
                 (258, 700), (282, 728), (150, 736)]
    right_half = [(472, 606), (372, 596), (340, 630), (374, 650), (336, 680),
                  (378, 700), (350, 730), (472, 734)]
    cv.poly([(300, 600), (345, 600), (360, 734), (292, 734)], hx("#3E1A20"))
    for sx in (308, 330):                               # sprung coils
        pts = [(sx + 11 * math.sin(t * 1.15), 636 + t * 6.5) for t in range(15)]
        cv.line(pts, 5, hx("#B8C2C6"))
    cv.poly(left_half, burg_l)
    cv.poly(right_half, burg_l)
    fluff(322, 572, 96, 52, n=30, rmin=14, rmax=38)     # the eruption
    broken = [(448, 600), (506, 626), (498, 792), (448, 792)]  # right arm, slumped
    drop(broken, 14, 10, 0.3)
    cv.poly(broken, burg_d)
    cv.ellipse(478, 618, 34, 20, burg, rot=0.45)
    for x in (90, 430):
        cv.rect(x, 790, 20, 34, hx("#4A2E1E"))          # legs
    fluff(215, 812, 150, 40, n=26, rmin=14, rmax=36)    # spill at its feet

    # ---- evidence trail: fluff paw-prints from sofa to suspect ---------
    for i, (px, py) in enumerate([(408, 912), (478, 952)]):
        fluff(px, py, 34, 19, n=9, rmin=9, rmax=19)
        for dx in (-18, 0, 18):
            cv.circle(px + dx, py - 20, 7, cream)

    # ---- the suspect's throne: a mound of the very same fluff ----------
    cv.ellipse(760, 902, 272, 48, shadow, 0.4)          # long shadow, right
    fluff(725, 862, 248, 92, n=52, rmin=24, rmax=58)

    # tail plume curling out behind, cream-tipped
    for i in range(9):
        t = i / 8
        x = 838 + 118 * t
        y = 800 - 118 * math.sin(t * 1.9)
        cv.circle(x, y, 42 - 14 * t, gold_d)
    
    # ---- the cape: torn burgundy cushion fabric, worn with pride -------
    cape = curve([((748, 440), (884, 470), (962, 548), (982, 656)),
                  ((940, 640), (924, 672), (934, 718)),
                  ((892, 688), (864, 714), (858, 764)),
                  ((818, 714), (792, 680), (788, 624)),
                  ((784, 540), (772, 482), (748, 440))])
    drop(cape, 16, 12, 0.3)
    cv.poly(cape, burg)
    cv.line(curve([((812, 492), (878, 560), (902, 650), (896, 716))]),
            7, burg_d, 0.8)                             # fold
    cv.line(curve([((846, 512), (912, 574), (944, 636), (948, 688))]),
            7, burg_l, 0.7)                             # fold highlight
    for x, y in [(982, 656), (934, 718), (858, 764), (906, 740), (952, 688)]:
        cv.circle(x, y, 13, cream)                      # fluff trim on the tear
    cv.circle(906, 592, 12, hx("#55202A"))              # cushion button, kept

    # ---- body: seated profile, chest out -------------------------------
    body = curve([((632, 452), (584, 540), (572, 680), (588, 800)),
                  ((596, 848), (640, 868), (712, 868)),
                  ((800, 868), (862, 846), (876, 770)),
                  ((888, 660), (852, 540), (792, 478)),
                  ((736, 432), (672, 424), (632, 452))])
    drop(body, 16, 12, 0.28)
    cv.poly(body, gold)
    shade = curve([((792, 478), (852, 540), (888, 660), (876, 770)),
                   ((862, 846), (800, 868), (742, 868)),
                   ((796, 760), (806, 600), (792, 478))])
    cv.poly(shade, gold_d, 0.55)                        # far side in shade
    cv.ellipse(798, 748, 92, 112, gold_d, 0.75, rot=-0.28)   # haunch
    cv.arc(798, 748, 92, 112, 2.2, 4.4, 6, hx("#A8641F"), 0.7, rot=-0.28)
    # front legs, straight as a statue's
    for x, tone in [(598, hx("#DE9A3E")), (676, gold)]:
        leg = [(x + 4, 672), (x + 50, 672), (x + 48, 852), (x + 6, 852)]
        cv.poly(leg, tone)
        cv.ellipse(x + 28, 860, 40, 21, cream)
        for dx in (-14, 4):
            cv.line([(x + 28 + dx, 848), (x + 28 + dx, 866)], 4,
                    hx("#C9A86A"), 0.55)                # toes
    cv.line([(666, 690), (662, 848)], 6, hx("#A8641F"), 0.65)
    cv.line([(604, 690), (606, 848)], 5, hx("#A8641F"), 0.45)
    cv.ellipse(738, 872, 58, 23, cream)                 # hind paw, forward
    for dx in (-22, 0, 22):
        cv.line([(738 + dx, 862), (738 + dx, 876)], 3, hx("#C9A86A"), 0.55)

    # ---- head: chin up, eyes shut, utterly innocent --------------------
    head = curve([((668, 252), (752, 252), (816, 306), (828, 392)),
                  ((836, 462), (796, 512), (722, 524)),
                  ((648, 534), (574, 508), (552, 452)),
                  ((536, 402), (566, 330), (606, 284)),
                  ((626, 262), (646, 254), (668, 252))])
    drop(head, 14, 10, 0.25)
    cv.poly(head, gold_l)
    for i in range(5):                                  # cheek fluff scallops
        cv.circle(812 - i * 8, 448 + i * 18, 26, gold)
    ear = curve([((748, 292), (820, 306), (846, 386), (834, 478)),
                 ((826, 532), (782, 556), (750, 526)),
                 ((716, 492), (712, 396), (748, 292))])
    cv.poly(ear, gold_d)
    cv.poly(curve([((762, 330), (806, 360), (812, 440), (788, 500)),
                   ((758, 470), (746, 400), (762, 330))]), hx("#B96F24"), 0.8)
    cv.ellipse(700, 300, 74, 34, white, 0.35, rot=-0.25)  # forehead light
    # muzzle lifted high, cream, nose shining
    cv.ellipse(602, 428, 82, 56, cream, rot=-0.16)
    cv.ellipse(612, 452, 62, 36, white, 0.7, rot=-0.1)
    cv.ellipse(536, 402, 31, 24, hx("#2A1A12"), rot=-0.35)
    cv.circle(526, 392, 8, white, 0.9)
    cv.line(curve([((566, 464), (606, 492), (646, 488), (668, 462))]),
            8, ink)                                     # smug little smile
    cv.circle(676, 458, 6, ink)                         # smile dimple
    # shut eyes, brows raised in saintly surprise
    cv.arc(632, 372, 31, 17, math.pi * 1.08, math.pi * 1.92, 10, ink)
    cv.arc(738, 364, 28, 15, math.pi * 1.08, math.pi * 1.92, 10, ink)
    cv.arc(632, 330, 34, 16, math.pi * 1.15, math.pi * 1.85, 8, hx("#8A5416"))
    cv.arc(738, 322, 31, 15, math.pi * 1.15, math.pi * 1.85, 8, hx("#8A5416"))
    cv.ellipse(648, 438, 26, 15, hx("#F09A7A"), 0.45)   # pleased blush
    for x, y, r in [(668, 246, 17), (700, 238, 21), (732, 248, 15)]:
        cv.circle(x, y, r, white)                       # fluff tuft, unnoticed

    # ---- the beard: white fluff worn under the chin --------------------
    fluff(642, 548, 76, 34, n=24, rmin=13, rmax=29)
    cv.circle(758, 492, 17, burg_d)                     # cape clasp button
    cv.circle(758, 492, 7, burg_l)
    fluff(716, 512, 44, 26, n=12, rmin=10, rmax=22)     # fluff collar

    flap = curve([((742, 478), (838, 500), (908, 566), (932, 652)),
                  ((896, 640), (878, 668), (884, 712)),
                  ((846, 682), (820, 700), (812, 744)),
                  ((786, 690), (776, 600), (760, 528)),
                  ((754, 504), (748, 490), (742, 478))])
    cv.poly(flap, burg)                                 # cape over the back
    cv.line(curve([((792, 522), (846, 580), (868, 656), (862, 706))]),
            7, burg_d, 0.85)
    cv.line(curve([((824, 540), (878, 596), (902, 646), (904, 684))]),
            6, burg_l, 0.8)
    for x, y, r in [(930, 654, 9), (886, 710, 11), (814, 742, 8)]:
        cv.circle(x, y, r, cream)                       # fluff on the torn hem
    cv.circle(862, 612, 11, hx("#55202A"))              # cushion button
    cv.circle(758, 492, 17, burg_d)                     # clasp, on top again
    cv.circle(758, 492, 7, burg_l)

    # ---- drifting fluff in the sunbeam + soft foreground puffs ---------
    for _ in range(10):
        x = 260 + rand() * 430
        y = 200 + rand() * 520
        cv.circle(x, y, 3 + rand() * 6, white, 0.55)
    for cx, cy in [(18, 1006), (1006, 1000)]:
        fluff(cx, cy, 78, 50, n=16, rmin=20, rmax=44, alpha=0.97)
    # gentle vignette so the suspect holds the light
    for i in range(26):
        cv.rect(0, i * 3, 1024, 3, shadow, 0.006 * (26 - i))
        cv.rect(1024 - i * 3 - 3, 0, 3, 1024, shadow, 0.005 * (26 - i))


def main():
    cv = Canvas()
    draw_scene(cv)
    rgb = downsample(cv)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), rgb)


if __name__ == "__main__":
    main()

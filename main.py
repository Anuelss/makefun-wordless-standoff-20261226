#!/usr/bin/env python3
"""High Noon on the Rug.

Draws one wordless picture: a round robot vacuum in a western standoff
with one stubborn sock on a living room rug. Pure Python standard
library only, fully offline and deterministic. The scene is rendered
at double size and averaged down for smooth edges, then written as a
PNG to the harness output path.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final picture is SIZE by SIZE pixels
SS = 2               # supersampling factor while drawing
W = SIZE * SS
H = SIZE * SS

# Palette, warm living room at high noon.
INK = (58, 36, 28)           # outline brown
WALL_TOP = (250, 222, 168)
WALL_LOW = (238, 190, 128)
FLOOR_TOP = (176, 118, 74)
FLOOR_LOW = (128, 80, 48)
SOFA = (86, 128, 124)
SOFA_DARK = (64, 102, 100)
RUG_RED = (158, 52, 44)
RUG_FIELD = (178, 70, 54)
RUG_CREAM = (240, 214, 170)
RUG_TEAL = (70, 122, 118)
VAC_BODY = (52, 58, 68)
VAC_TOP = (96, 108, 124)
VAC_TOP_LIGHT = (128, 142, 160)
VAC_ACCENT = (238, 138, 44)
EYE_GLOW = (255, 190, 64)
HAT = (146, 96, 52)
HAT_DARK = (110, 68, 36)
SOCK = (246, 238, 222)
SOCK_SHADE = (222, 208, 182)
STRIPE_RED = (196, 58, 48)
STRIPE_TEAL = (58, 128, 128)
DUST = (246, 226, 188)
SHADOW = (70, 38, 26)


class Canvas:
    """Tiny RGB raster canvas with scanline shape fills."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def _span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= self.h:
            return
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        if x1 <= x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            inv = 255 - alpha
            r, g, b = color
            px = self.px
            i = base
            for _ in range(n):
                px[i] = (r * alpha + px[i] * inv) // 255
                px[i + 1] = (g * alpha + px[i + 1] * inv) // 255
                px[i + 2] = (b * alpha + px[i + 2] * inv) // 255
                i += 3

    def fill_all(self, color):
        self.px[:] = bytes(color) * (self.w * self.h)

    def vgrad(self, y0, y1, top, low):
        """Vertical gradient band across the full width."""
        y0 = int(y0 * SS)
        y1 = int(y1 * SS)
        span = max(1, y1 - y0)
        for y in range(y0, y1):
            t = (y - y0) / span
            color = tuple(int(top[c] + (low[c] - top[c]) * t)
                          for c in range(3))
            self._span(y, 0, self.w, color, 255)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, int(x0 * SS), int(x1 * SS), color, alpha)

    def polygon(self, points, color, alpha=255):
        """Scanline polygon fill. Points are in final picture units."""
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        y_start = max(0, int(math.floor(min(ys))))
        y_end = min(self.h - 1, int(math.ceil(max(ys))))
        count = len(pts)
        for y in range(y_start, y_end + 1):
            yc = y + 0.5
            nodes = []
            for i in range(count):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % count]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(math.ceil(nodes[i])),
                           int(math.floor(nodes[i + 1])) + 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y_start = max(0, int(cy - ry))
        y_end = min(self.h - 1, int(cy + ry))
        for y in range(y_start, y_end + 1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            self._span(y, int(cx - half), int(cx + half) + 1, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        """Thick line with round caps, stamped along its length."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * SS / max(1.0, width * SS * 0.35)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        r, color, alpha)

    def polyline(self, points, width, color, alpha=255, closed=False):
        pts = list(points)
        if closed and pts:
            pts.append(pts[0])
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color, alpha)

    def downsample(self):
        """Average each SS by SS block into the final picture bytes."""
        out = bytearray(SIZE * SIZE * 3)
        src = self.px
        row = self.w * 3
        area = SS * SS
        for y in range(SIZE):
            base_src = y * SS * row
            base_out = y * SIZE * 3
            for x in range(SIZE):
                i = base_src + x * SS * 3
                r = g = b = 0
                for dy in range(SS):
                    j = i + dy * row
                    for dx in range(SS):
                        k = j + dx * 3
                        r += src[k]
                        g += src[k + 1]
                        b += src[k + 2]
                o = base_out + x * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return bytes(out)


def bezier(p0, p1, p2, p3, steps=24):
    """Sample a cubic bezier curve into a list of points."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
        y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
        pts.append((x, y))
    return pts


def arc_points(cx, cy, rx, ry, start_deg, end_deg, steps=40):
    pts = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return pts


def diamond(cv, cx, cy, rx, ry, color, alpha=255):
    cv.polygon([(cx, cy - ry), (cx + rx, cy), (cx, cy + ry),
                (cx - rx, cy)], color, alpha)


def draw_room(cv):
    # Wall and floor.
    cv.vgrad(0, 486, WALL_TOP, WALL_LOW)
    cv.vgrad(486, SIZE, FLOOR_TOP, FLOOR_LOW)
    # Floorboards: converging seams and soft plank bands.
    for i in range(-4, 9):
        x_top = 512 + i * 92
        x_low = 512 + i * 215
        cv.line(x_top, 490, x_low, SIZE, 3, (110, 68, 40), 120)
    for y, alpha in ((560, 60), (660, 70), (790, 80), (940, 90)):
        cv.rect(0, y, SIZE, y + 4, (110, 68, 40), alpha)
    # Baseboard.
    cv.rect(0, 462, SIZE, 490, (214, 164, 112))
    cv.rect(0, 462, SIZE, 470, (232, 190, 138))

    # Round window with the noon sun, centred behind the duel.
    cv.circle(512, 205, 168, (255, 236, 190), 90)      # halo
    cv.circle(512, 205, 150, (255, 242, 205))
    cv.circle(512, 205, 132, (255, 224, 150))
    cv.circle(512, 205, 86, (255, 196, 92))            # sun disc
    cv.circle(512, 205, 64, (255, 214, 120))
    # Window frame ring and cross bars.
    cv.polyline(arc_points(512, 205, 150, 150, 0, 360, 72), 13, HAT_DARK)
    cv.line(512, 58, 512, 352, 10, HAT_DARK)
    cv.line(365, 205, 659, 205, 10, HAT_DARK)
    # Distant rooftops silhouette inside the window, low and quiet.
    cv.polygon([(392, 318), (392, 272), (448, 240), (504, 272),
                (504, 318)], (214, 150, 96), 160)
    cv.polygon([(520, 318), (520, 282), (576, 252), (632, 282),
                (632, 318)], (200, 136, 86), 160)

    # Small framed picture on the left wall, abstract hills only.
    cv.rect(86, 120, 238, 252, HAT_DARK)
    cv.rect(100, 134, 224, 238, (244, 226, 188))
    cv.polygon([(100, 238), (150, 176), (196, 238)], (150, 160, 110))
    cv.polygon([(150, 238), (196, 196), (224, 238)], (116, 140, 96))
    cv.circle(196, 162, 16, (246, 186, 92))

    # Potted cactus on the right, a quiet western wink.
    cv.polygon([(852, 470), (866, 402), (934, 402), (948, 470)],
               (178, 96, 62))
    cv.rect(858, 388, 942, 408, (196, 112, 72))
    cv.line(900, 392, 900, 268, 34, (84, 140, 92))
    cv.line(900, 330, 856, 330, 24, (84, 140, 92))
    cv.line(856, 330, 856, 282, 24, (84, 140, 92))
    cv.line(900, 306, 942, 306, 24, (84, 140, 92))
    cv.line(942, 306, 942, 262, 24, (84, 140, 92))
    cv.circle(900, 252, 11, (232, 120, 130))            # one flower

    # Sofa back behind the rug, low contrast so the duel pops.
    cv.polygon([(70, 560), (70, 452), (120, 420), (904, 420),
                (954, 452), (954, 560)], SOFA)
    cv.rect(70, 452, 954, 560, SOFA)
    for x in (300, 512, 724):
        cv.line(x, 438, x, 548, 5, SOFA_DARK, 170)
    cv.ellipse(112, 500, 52, 78, SOFA_DARK)
    cv.ellipse(912, 500, 52, 78, SOFA_DARK)
    cv.rect(70, 540, 954, 566, SOFA_DARK)

    # Shaft of noon light falling from the window onto the rug.
    cv.polygon([(420, 330), (604, 330), (760, 900), (264, 900)],
               (255, 240, 200), 42)


def draw_rug(cv):
    # Big rug in perspective, the arena of the duel.
    outer = [(196, 592), (828, 592), (986, 1006), (38, 1006)]
    cv.polygon([(x, y + 14) for x, y in outer], SHADOW, 110)
    cv.polygon(outer, RUG_RED)
    inner = [(232, 622), (792, 622), (926, 972), (98, 972)]
    cv.polygon(inner, RUG_FIELD)
    cv.polyline(outer, 6, RUG_CREAM, 200, closed=True)
    cv.polyline(inner, 5, RUG_CREAM, 220, closed=True)
    # Diamond pattern, growing with perspective.
    rows = [(668, 15, 10), (736, 20, 13), (824, 27, 18), (928, 36, 24)]
    for row_y, rx, ry in rows:
        # Keep every diamond inside the rug edges at that row.
        half_width = 250 + (row_y - 620) * 0.55
        for k in range(-3, 4):
            cx = 512 + k * half_width / 3.0
            if abs(cx - 512) + rx > half_width + 8:
                continue
            color = RUG_CREAM if k % 2 == 0 else RUG_TEAL
            diamond(cv, cx, row_y, rx, ry, color, 150)
    # Centre medallion where the two shadows meet.
    diamond(cv, 512, 812, 150, 62, RUG_CREAM, 90)
    diamond(cv, 512, 812, 104, 42, RUG_TEAL, 80)
    # Fringe along the near edge.
    for x in range(70, 970, 26):
        cv.line(x, 1004, x - 6, 1022, 5, RUG_CREAM, 200)
    # Spotlight pool in the middle of the arena.
    cv.ellipse(512, 812, 330, 120, (255, 240, 200), 46)


def draw_vacuum(cv):
    cx, base = 292, 806
    # Long shadow reaching toward the sock.
    cv.polygon([(cx - 180, base - 6), (cx + 210, base - 22),
                (cx + 330, base + 44), (cx - 120, base + 52)],
               SHADOW, 135)
    cv.ellipse(cx + 10, base + 8, 238, 40, SHADOW, 130)

    # Side brush first, so the body overlaps its hub: five distinct
    # bristles splayed like a gunslinger's fingers, ready to draw.
    # A dark underlay stroke keeps each bristle separate and readable.
    hub = (488, 786)
    for ang, length in ((-46, 78), (-24, 96), (-2, 104), (20, 96),
                        (42, 80)):
        a = math.radians(ang)
        tip = (hub[0] + length * math.cos(a),
               hub[1] + length * 0.58 * math.sin(a) + 10)
        mid = (hub[0] + length * 0.55 * math.cos(a),
               hub[1] + length * 0.32 * math.sin(a) + 14)
        cv.polyline([hub, mid, tip], 17, INK, 220)
        cv.polyline([hub, mid, tip], 11, (244, 202, 88))
        cv.polyline([hub, mid, tip], 5, (254, 230, 150))
        cv.circle(tip[0], tip[1], 8, (220, 164, 56))
        cv.polyline(arc_points(tip[0], tip[1], 8, 8, 0, 360, 16),
                    3, INK, 180)
    cv.circle(hub[0], hub[1], 20, VAC_BODY)
    cv.circle(hub[0], hub[1], 10, VAC_ACCENT)

    # Body: dark side wall, then the top disc.
    cv.ellipse(cx, base - 58, 218, 92, VAC_BODY)
    cv.rect(cx - 218, base - 108, cx + 218, base - 56, VAC_BODY)
    cv.ellipse(cx, base - 108, 218, 92, VAC_TOP)
    cv.ellipse(cx - 26, base - 122, 168, 66, VAC_TOP_LIGHT, 150)
    cv.polyline(arc_points(cx, base - 108, 218, 92, 0, 360, 72),
                7, INK, 200)
    cv.polyline(arc_points(cx, base - 58, 218, 92, 8, 172, 48),
                7, INK, 200)
    # Front bumper band facing the sock, with an orange stripe.
    bumper = arc_points(cx, base - 82, 214, 92, -52, 58, 36)
    cv.polyline(bumper, 30, (34, 38, 46))
    stripe = arc_points(cx, base - 82, 220, 96, -40, 46, 36)
    cv.polyline(stripe, 9, VAC_ACCENT)
    # Top panel ring and buttons.
    cv.polyline(arc_points(cx - 10, base - 112, 140, 56, 0, 360, 60),
                5, (70, 80, 94), 200)
    cv.circle(cx - 120, base - 96, 11, (70, 80, 94))
    cv.circle(cx - 120, base - 96, 5, EYE_GLOW)
    cv.circle(cx + 96, base - 142, 9, (70, 80, 94))

    # Lidar turret on the left of the top disc, sensor eye watching.
    tx, ty = cx - 92, base - 158
    cv.rect(tx - 52, ty, tx + 52, ty + 34, (40, 46, 56))
    cv.ellipse(tx, ty + 34, 52, 17, (40, 46, 56))
    cv.ellipse(tx, ty, 52, 17, (84, 96, 112))
    cv.polyline(arc_points(tx, ty, 52, 17, 0, 360, 40), 5, INK, 180)
    cv.circle(tx + 34, ty + 16, 8, (232, 72, 56))      # red sensor
    cv.circle(tx + 37, ty + 13, 3, (255, 210, 200))

    # Cowboy hat tilted low over the front, gunslinger style.
    hx, hy = cx + 104, base - 176
    brim = []
    for i in range(49):
        a = math.radians(i * 360 / 48)
        x = hx + 108 * math.cos(a)
        y = hy + 27 * math.sin(a) + 16 * math.cos(a)   # tilt toward sock
        brim.append((x, y))
    cv.polygon([(x, y + 9) for x, y in brim], HAT_DARK)
    cv.polygon(brim, HAT)
    cv.polyline(brim, 6, INK, 190, closed=True)
    crown = (bezier((hx - 58, hy + 4), (hx - 56, hy - 62),
                    (hx - 22, hy - 84), (hx + 2, hy - 76))
             + bezier((hx + 2, hy - 76), (hx + 34, hy - 84),
                      (hx + 62, hy - 58), (hx + 64, hy + 10)))
    cv.polygon(crown, HAT)
    cv.polyline(crown, 6, INK, 190)
    cv.polyline(bezier((hx - 58, hy - 6), (hx - 10, hy + 12),
                       (hx + 30, hy + 14), (hx + 64, hy + 2)),
                13, (122, 52, 40))                     # hat band
    cv.ellipse(hx + 4, hy - 72, 26, 10, HAT_DARK, 160)  # crown dent

    # The squint: one narrowed glowing eye under an angry brow,
    # big enough to read at thumbnail size.
    cv.line(436, 692, 498, 712, 15, INK)
    cv.ellipse(472, 726, 34, 11, INK, 230)
    cv.ellipse(472, 726, 30, 8, EYE_GLOW)
    cv.ellipse(466, 724, 16, 4, (255, 232, 170), 200)
    cv.circle(488, 726, 6, (120, 60, 10))
    # Small sensor dots along the bumper.
    for ang in (-30, -6, 20):
        a = math.radians(ang)
        cv.circle(cx + 196 * math.cos(a), base - 82 + 84 * math.sin(a),
                  6, (150, 170, 190))

    # Tension sweat drop flying off the hat brim.
    drop = bezier((hx + 128, hy - 44), (hx + 140, hy - 18),
                  (hx + 142, hy - 2), (hx + 128, hy + 4))
    drop += bezier((hx + 128, hy + 4), (hx + 114, hy - 2),
                   (hx + 116, hy - 18), (hx + 128, hy - 44))
    cv.polygon(drop, (120, 196, 236))
    cv.circle(hx + 123, hy - 8, 4, (230, 248, 255))


def sock_outline():
    """Sock silhouette leaning toward the vacuum, toe pointing left."""
    pts = []
    # Cuff top edge, tilted with the lean.
    pts += bezier((724, 452), (760, 438), (800, 438), (828, 452))
    # Back of the leg down to the heel.
    pts += bezier((828, 452), (836, 560), (832, 650), (846, 716))
    # Heel bump and sole.
    pts += bezier((846, 716), (858, 766), (838, 800), (786, 804))
    pts += bezier((786, 804), (726, 808), (680, 806), (652, 792))
    # Rounded toe cap rising at the front.
    pts += bezier((652, 792), (632, 776), (634, 742), (664, 726))
    # Top of the foot back to the ankle.
    pts += bezier((664, 726), (700, 706), (722, 696), (726, 660))
    # Front of the leg up to the cuff.
    pts += bezier((726, 660), (722, 580), (720, 510), (724, 452))
    return pts


def draw_sock(cv):
    # Long shadow reaching back toward the vacuum.
    cv.polygon([(648, 798), (852, 792), (560, 856), (520, 830)],
               SHADOW, 130)
    cv.ellipse(756, 812, 128, 24, SHADOW, 130)

    outline = sock_outline()
    cv.polygon(outline, SOCK)
    # Soft shading down the back of the leg and under the foot.
    shade = (bezier((828, 452), (836, 560), (832, 650), (846, 716))
             + bezier((846, 716), (858, 766), (838, 800), (786, 804))
             + [(770, 780), (786, 700), (788, 540), (786, 452)])
    cv.polygon(shade, SOCK_SHADE, 170)
    # Ribbing on the leg, faint vertical lines.
    for x in (742, 758, 774):
        cv.line(x, 520, x - 2, 668, 4, SOCK_SHADE, 200)

    # Striped cuff: red and teal bands across the top of the leg.
    cuff_bands = [(452, 478, STRIPE_RED), (478, 496, SOCK),
                  (496, 518, STRIPE_TEAL), (518, 532, STRIPE_RED)]
    for y0, y1, color in cuff_bands:
        lean0 = (y0 - 452) * 0.02
        lean1 = (y1 - 452) * 0.02
        cv.polygon([(723 + lean0, y0), (829 + lean0, y0 + 2),
                    (830 + lean1, y1), (722 + lean1, y1)],
                   color)
    # Heel patch and toe cap in matching red.
    heel = (bezier((846, 716), (858, 766), (838, 800), (786, 804))
            + bezier((786, 804), (792, 762), (806, 730), (846, 716)))
    cv.polygon(heel, STRIPE_RED)
    toe = (bezier((652, 792), (632, 776), (634, 742), (664, 726))
           + bezier((664, 726), (682, 752), (684, 780), (676, 800))
           + [(652, 792)])
    cv.polygon(toe, STRIPE_TEAL)

    # Bold outline so the sock reads at thumbnail size.
    cv.polyline(outline, 9, INK, 235, closed=True)
    cv.line(722, 534, 832, 536, 6, INK, 160)

    # Determined face on the leg: slanted brows, narrowed eyes,
    # one flat unimpressed mouth.
    cv.line(736, 584, 762, 596, 9, INK)
    cv.line(816, 584, 790, 596, 9, INK)
    cv.ellipse(750, 608, 9, 6, INK)
    cv.ellipse(802, 608, 9, 6, INK)
    cv.line(758, 646, 796, 646, 8, INK)
    # Rosy cheek of effort.
    cv.ellipse(824, 632, 13, 9, (240, 160, 140), 150)

    # Sweat drop of pure stubbornness.
    drop = bezier((862, 500), (876, 528), (878, 546), (862, 552))
    drop += bezier((862, 552), (846, 546), (848, 528), (862, 500))
    cv.polygon(drop, (120, 196, 236))
    cv.circle(856, 538, 4, (230, 248, 255))

    # Toe tapping with impatience: small motion arcs by the toe.
    for r in (26, 44):
        cv.polyline(arc_points(646, 762, r, r * 0.8, 130, 215, 20),
                    6, INK, 130)


def draw_duel_air(cv):
    # Dust puffs hanging in the empty space between the rivals.
    puffs = [(560, 796, 34), (606, 822, 26), (524, 828, 22),
             (586, 766, 18), (640, 800, 16), (492, 812, 20)]
    for x, y, r in puffs:
        cv.ellipse(x, y, r, r * 0.62, DUST, 120)
        cv.ellipse(x - r * 0.3, y - r * 0.25, r * 0.55, r * 0.36,
                   (255, 244, 214), 130)
    # Tumbleweed dust ball rolling through the middle of the duel,
    # kept clear of the brush so both read as separate jokes.
    tx, ty = 540, 878
    cv.ellipse(tx, ty + 20, 44, 10, SHADOW, 110)
    for r, start in ((30, 10), (24, 70), (18, 140), (27, 210),
                     (15, 300), (21, 30), (12, 190), (26, 320),
                     (17, 95)):
        cv.polyline(arc_points(tx, ty, r, r * 0.86, start, start + 230, 28),
                    5, (168, 124, 78), 200)
    cv.line(tx - 70, ty + 6, tx - 40, ty + 2, 5, DUST, 170)
    cv.line(tx - 88, ty + 18, tx - 48, ty + 14, 5, DUST, 140)
    # Dust motes drifting in the light shaft.
    motes = [(470, 420), (540, 470), (500, 540), (580, 580),
             (452, 610), (616, 500), (512, 660), (428, 520)]
    for x, y in motes:
        cv.circle(x, y, 4, (255, 246, 220), 170)
    # Vignette to close the frame like a western poster.
    for i in range(7):
        inset = i * 16
        alpha = 16
        cv.rect(0, inset, SIZE, inset + 16, (60, 32, 20), alpha)
        cv.rect(0, SIZE - inset - 16, SIZE, SIZE - inset,
                (60, 32, 20), alpha)
        cv.rect(inset, 0, inset + 16, SIZE, (60, 32, 20), alpha)
        cv.rect(SIZE - inset - 16, 0, SIZE - inset, SIZE,
                (60, 32, 20), alpha)


def render():
    cv = Canvas(W, H)
    cv.fill_all(WALL_TOP)
    draw_room(cv)
    draw_rug(cv)
    draw_vacuum(cv)
    draw_sock(cv)
    draw_duel_air(cv)
    return cv.downsample()


def encode_png(rgb):
    """Encode raw RGB bytes as a PNG using only zlib and struct."""
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)                       # filter type none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    png = encode_png(render())
    # Harness output path first, local fallback only if it is not
    # writable in this environment.
    targets = ["/output/entry.png",
               os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")]
    last_error = None
    for target in targets:
        try:
            folder = os.path.dirname(target)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(target, "wb") as handle:
                handle.write(png)
            print("wrote", target, len(png), "bytes")
            return
        except OSError as error:
            last_error = error
    raise SystemExit("could not write the picture: %s" % last_error)


if __name__ == "__main__":
    main()

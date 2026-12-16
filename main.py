#!/usr/bin/env python3
"""Sofa-fluff denial: a proud golden retriever in the middle of the mess.

Pure standard library. The picture is drawn with a small scanline rasteriser
at 2x supersampling, box-downsampled to 1024x1024, and encoded as PNG with
zlib/struct. A fixed seed keeps every run byte-identical.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
S = SIZE * SS


class Canvas:
    def __init__(self):
        self.buf = bytearray(S * S * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= S:
            return
        x0 = max(0, x0)
        x1 = min(S - 1, x1)
        if x1 < x0:
            return
        start = (y * S + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), color)

    def rrect(self, x0, y0, x1, y1, r, color):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            dy = max(y0 + r - y, y - (y1 - r), 0.0)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
            self._span(yy, int((x0 + inset) * SS), int((x1 - inset) * SS), color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def rellipse(self, cx, cy, rx, ry, deg, color):
        """Rotated ellipse, solved per scanline as a quadratic in x."""
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        reach = math.hypot(rx, ry)
        # ((x-cx)ca + (y-cy)sa)^2/rx^2 + (-(x-cx)sa + (y-cy)ca)^2/ry^2 <= 1
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        for yy in range(int((cy - reach) * SS), int((cy + reach) * SS) + 1):
            dy = yy / SS - cy
            B = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            C = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
            disc = B * B - 4.0 * A * C
            if disc < 0:
                continue
            root = math.sqrt(disc)
            self._span(yy, int((cx + (-B - root) / (2 * A)) * SS),
                       int((cx + (-B + root) / (2 * A)) * SS), color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), color)

    def disc(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, x0, y0, x1, y1, w, color):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2.0, color)

    def polyline(self, pts, w, color, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], w, color)

    def bezier(self, p0, p1, p2, p3, n=40):
        pts = []
        for i in range(n + 1):
            t = i / n
            u = 1.0 - t
            pts.append((
                u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
            ))
        return pts

    def curve(self, p0, p1, p2, p3, w, color):
        self.polyline(self.bezier(p0, p1, p2, p3), w, color)

    def blob(self, cx, cy, rx, ry, wobble, seed, color):
        """Organic closed blob from a wobbled radial outline."""
        rng = random.Random(seed)
        phases = [rng.uniform(0, 6.28) for _ in range(3)]
        pts = []
        for i in range(48):
            t = i / 48 * 2 * math.pi
            k = 1.0 + wobble * (0.5 * math.sin(3 * t + phases[0])
                                + 0.3 * math.sin(5 * t + phases[1])
                                + 0.2 * math.sin(8 * t + phases[2]))
            pts.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
        self.polygon(pts, color)
        return pts

    def text(self, msg, cx, cy, scale, w, color):
        advance = 5.2 * scale
        x = cx - advance * len(msg) / 2.0
        for ch in msg:
            for stroke in FONT.get(ch, []):
                pts = [(x + px * scale, cy + (py - 3) * scale) for px, py in stroke]
                self.polyline(pts, w, color)
            x += advance


# Stroke font on a 4x6 grid (x right, y down), one polyline list per glyph.
FONT = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.7, 4), (3.3, 4)]],
    "B": [[(0, 6), (0, 0), (2.6, 0), (3.6, 1.2), (2.6, 2.8), (0, 2.8)],
          [(2.6, 2.8), (3.8, 4.2), (2.8, 6), (0, 6)]],
    "C": [[(3.8, 1.2), (2.4, 0), (0.8, 0.8), (0, 3), (0.8, 5.2), (2.4, 6), (3.8, 4.8)]],
    "D": [[(0, 6), (0, 0), (2.2, 0), (4, 2), (4, 4), (2.2, 6), (0, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    "G": [[(3.8, 1.2), (2.4, 0), (0.8, 0.8), (0, 3), (0.8, 5.2), (2.4, 6),
           (4, 5.4), (4, 3.4), (2.4, 3.4)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)], [(0.6, 0), (3.4, 0)], [(0.6, 6), (3.4, 6)]],
    "J": [[(4, 0), (4, 4.8), (2.8, 6), (0.8, 5.6), (0, 4.2)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0.4, 3.2)], [(1.2, 2.6), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(2, 0), (3.6, 0.8), (4, 3), (3.6, 5.2), (2, 6), (0.4, 5.2),
           (0, 3), (0.4, 0.8), (2, 0)]],
    "P": [[(0, 6), (0, 0), (2.8, 0), (4, 1.4), (2.8, 3), (0, 3)]],
    "Q": [[(2, 0), (3.6, 0.8), (4, 3), (3.6, 5.2), (2, 6), (0.4, 5.2),
           (0, 3), (0.4, 0.8), (2, 0)], [(2.6, 4.2), (4.2, 6.2)]],
    "R": [[(0, 6), (0, 0), (2.8, 0), (4, 1.4), (2.8, 3), (0, 3)],
          [(2.2, 3), (4, 6)]],
    "S": [[(3.8, 1), (2.4, 0), (0.7, 0.7), (0.4, 2), (2, 3), (3.6, 3.8),
           (3.4, 5.3), (1.8, 6), (0.2, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 4.6), (1, 6), (3, 6), (4, 4.6), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (0.9, 6), (2, 2.6), (3.1, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 2.8), (4, 0)], [(2, 2.8), (2, 6)]],
    "Z": [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    ".": [[(2, 5.9), (2.05, 6)]],
    "!": [[(2, 0), (2, 4.2)], [(2, 5.9), (2.05, 6)]],
    "'": [[(2, 0), (1.8, 1.4)]],
    " ": [],
}


# Palette: warm room, teal sofa, golden dog, white stuffing.
INK = (58, 38, 28)
WALL = (246, 226, 190)
WALL_SH = (236, 208, 164)
FLOOR = (176, 118, 74)
FLOOR_D = (150, 96, 58)
RUG = (178, 74, 66)
RUG_D = (150, 56, 52)
SOFA = (38, 116, 120)
SOFA_L = (58, 142, 144)
SOFA_D = (26, 88, 94)
SOFA_XD = (18, 64, 70)
GOLD = (232, 168, 74)
GOLD_L = (246, 196, 108)
GOLD_D = (196, 126, 48)
EAR = (168, 102, 44)
CREAM = (252, 238, 206)
FLUFF = (255, 252, 246)
FLUFF_SH = (206, 214, 224)
FLUFF_LN = (172, 184, 200)
RED = (196, 52, 48)
PINK = (244, 164, 150)


def puff(c, cx, cy, r, seed):
    """One cloud of sofa stuffing: shaded lobes with a soft outline."""
    rng = random.Random(seed)
    lobes = [(0, 0, 0.62), (-0.55, 0.18, 0.45), (0.55, 0.15, 0.48),
             (-0.25, -0.38, 0.42), (0.3, -0.35, 0.4), (0, 0.38, 0.45)]
    for dx, dy, k in lobes:
        jx, jy = rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)
        c.disc(cx + (dx + jx) * r, cy + (dy + jy) * r + r * 0.07, r * k + 3, FLUFF_LN)
    for dx, dy, k in lobes:
        c.disc(cx + dx * r, cy + dy * r + r * 0.07, r * k, FLUFF_SH)
    for dx, dy, k in lobes:
        c.disc(cx + dx * r, cy + dy * r - r * 0.05, r * k, FLUFF)


def fluff_bit(c, cx, cy, r, seed):
    rng = random.Random(seed)
    for _ in range(4):
        c.disc(cx + rng.uniform(-r, r) * 0.6, cy + rng.uniform(-r, r) * 0.45,
               r * rng.uniform(0.45, 0.7), FLUFF_SH)
    for _ in range(4):
        c.disc(cx + rng.uniform(-r, r) * 0.6, cy + rng.uniform(-r, r) * 0.45 - 2,
               r * rng.uniform(0.45, 0.7), FLUFF)


def paw_print(c, cx, cy, r, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    def rot(dx, dy):
        return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca
    x, y = rot(0, r * 0.35)
    c.rellipse(x, y, r * 0.72, r * 0.55, deg, FLUFF)
    for dx, dy in ((-0.85, -0.35), (-0.3, -0.72), (0.3, -0.72), (0.85, -0.35)):
        x, y = rot(dx * r, dy * r)
        c.rellipse(x, y, r * 0.3, r * 0.4, deg + dx * 24, FLUFF)


def tear(c, cx, cy, rx, ry, seed):
    """Jagged rip in a cushion with stuffing spilling out."""
    rng = random.Random(seed)
    pts = []
    for i in range(16):
        t = i / 16 * 2 * math.pi
        k = rng.uniform(0.55, 1.05)
        pts.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
    c.polygon(pts, SOFA_XD)
    inner = [(cx + (x - cx) * 0.72, cy + (y - cy) * 0.72) for x, y in pts]
    c.polygon(inner, (12, 44, 50))
    puff(c, cx - rx * 0.25, cy + ry * 0.1, rx * 0.55, seed + 1)
    puff(c, cx + rx * 0.45, cy - ry * 0.2, rx * 0.4, seed + 2)
    c.polyline(pts, 5, SOFA_XD, closed=True)


def spring(c, x, y, length, deg):
    a = math.radians(deg)
    pts = []
    for i in range(61):
        t = i / 60
        along = t * length
        side = math.sin(t * math.pi * 7) * 13 * (1 - t * 0.4)
        pts.append((x + along * math.cos(a) - side * math.sin(a),
                    y + along * math.sin(a) + side * math.cos(a)))
    c.polyline(pts, 7, (90, 96, 104))
    c.polyline(pts, 3, (196, 204, 214))


def room(c):
    c.rect(0, 0, SIZE, 742, WALL)
    for x in range(64, SIZE, 128):  # faint wallpaper stripes
        c.rect(x, 0, x + 34, 742, WALL_SH)
    c.rect(0, 742, SIZE, SIZE, FLOOR)
    c.rect(0, 730, SIZE, 746, (214, 184, 140))  # skirting board
    for i, y in enumerate(range(786, SIZE, 52)):  # floorboards
        c.line(0, y, SIZE, y, 4, FLOOR_D)
        for x in range((i * 173) % 340, SIZE, 340):
            c.line(x, y, x - 26, y + 52, 4, FLOOR_D)
    # Rug under the crime scene.
    c.ellipse(512, 884, 402, 108, RUG_D)
    c.ellipse(512, 880, 392, 102, RUG)
    c.ellipse(512, 880, 330, 80, (196, 92, 80))
    c.ellipse(512, 880, 262, 58, RUG)
    # Tilted picture frame, knocked askew by the blast.
    frame = [(96, 92), (268, 66), (292, 224), (120, 252)]
    c.polygon(frame, (120, 78, 44))
    inner = [(112, 108), (254, 86), (274, 210), (132, 234)]
    c.polygon(inner, (250, 240, 216))
    c.disc(196, 140, 30, GOLD)                      # portrait of the suspect
    c.rellipse(168, 152, 13, 30, 18, EAR)
    c.rellipse(224, 152, 13, 30, -18, EAR)
    c.ellipse(196, 158, 19, 14, CREAM)
    c.disc(185, 136, 4, INK)
    c.disc(207, 136, 4, INK)
    c.ellipse(196, 152, 7, 5, INK)
    c.polyline(frame, 6, (92, 56, 30), closed=True)
    # Wall clock, also crooked, hands at the moment of the incident.
    c.disc(846, 148, 72, (120, 78, 44))
    c.disc(846, 148, 62, (252, 246, 230))
    for i in range(12):
        t = i / 12 * 2 * math.pi
        c.line(846 + 50 * math.cos(t), 148 + 50 * math.sin(t),
               846 + 57 * math.cos(t), 148 + 57 * math.sin(t), 4, INK)
    c.line(846, 148, 846, 104, 7, INK)
    c.line(846, 148, 882, 166, 7, INK)
    c.disc(846, 148, 7, RED)


def sofa(c):
    # Backrest and cushions.
    c.rrect(146, 248, 878, 652, 64, SOFA_D)
    c.rrect(158, 258, 866, 642, 56, SOFA)
    c.rrect(196, 292, 478, 566, 42, SOFA_D)
    c.rrect(204, 300, 470, 558, 38, SOFA_L)
    c.rrect(546, 292, 828, 566, 42, SOFA_D)
    c.rrect(554, 300, 820, 558, 38, SOFA_L)
    for bx in (282, 392, 632, 742):  # cushion buttons
        for by in (372, 492):
            c.disc(bx, by, 8, SOFA_D)
            c.disc(bx - 2, by - 2, 3, SOFA_L)
    tear(c, 262, 420, 58, 72, 11)
    tear(c, 764, 408, 58, 70, 23)
    spring(c, 776, 452, 104, -52)
    spring(c, 248, 468, 88, 214)
    # Seat base, arms, legs.
    c.rrect(168, 592, 856, 768, 40, SOFA_D)
    c.rrect(180, 602, 844, 756, 34, SOFA)
    c.line(180, 668, 844, 668, 6, SOFA_D)
    tear(c, 252, 700, 62, 40, 37)
    tear(c, 776, 706, 58, 38, 41)
    for x0, x1 in ((96, 238), (786, 928)):
        c.rrect(x0, 452, x1, 782, 58, SOFA_D)
        c.rrect(x0 + 10, 462, x1 - 10, 772, 50, SOFA)
        c.rrect(x0 + 10, 462, x1 - 10, 566, 50, SOFA_L)
    for lx in (216, 782):
        c.polygon([(lx, 766), (lx + 26, 766), (lx + 20, 816), (lx + 4, 816)], (92, 56, 30))
    puff(c, 168, 500, 52, 51)   # stuffing draped over both arms
    puff(c, 862, 486, 58, 53)
    puff(c, 838, 612, 44, 57)


def dog(c):
    # Tail sweeping out to the right, feathered and pleased with itself.
    tail = c.bezier((630, 826), (748, 884), (848, 852), (862, 756))
    c.polyline(tail, 74, GOLD_D)
    c.polyline(tail, 56, GOLD)
    c.polyline(tail[18:], 40, GOLD_L)
    for i in range(6, 38, 5):  # feathering strokes
        x, y = tail[i]
        c.line(x, y, x + 26, y + 14, 6, GOLD_L)
    # Haunches and sitting body.
    c.ellipse(372, 772, 138, 128, GOLD_D)
    c.ellipse(652, 772, 138, 128, GOLD_D)
    c.ellipse(378, 766, 126, 118, GOLD)
    c.ellipse(646, 766, 126, 118, GOLD)
    c.ellipse(512, 668, 182, 238, GOLD_D)
    c.ellipse(512, 660, 172, 230, GOLD)
    c.blob(512, 690, 112, 178, 0.05, 7, CREAM)       # chest bib
    for i in range(5):                                # chest feathering
        y = 596 + i * 46
        c.curve((470, y), (492, y + 26), (532, y + 26), (554, y), 6, (232, 208, 168))
    # Front legs planted neatly, paws together: the picture of innocence.
    for lx in (448, 576):
        c.rrect(lx - 42, 676, lx + 42, 884, 40, GOLD_D)
        c.rrect(lx - 34, 684, lx + 34, 876, 34, GOLD_L)
        c.ellipse(lx, 888, 58, 30, GOLD_D)
        c.ellipse(lx, 884, 52, 26, CREAM)
        for tx in (-18, 0, 18):
            c.line(lx + tx, 866, lx + tx, 886, 5, GOLD_D)
    # Rear paws peeking out at the sides.
    for px, flip in ((306, -1), (718, 1)):
        c.rellipse(px, 884, 66, 30, flip * 14, GOLD_D)
        c.rellipse(px, 880, 58, 25, flip * 14, GOLD_L)
        for tx in (-22, 0, 22):
            c.line(px + tx, 864, px + tx + flip * 4, 884, 5, GOLD_D)
    # Collar with a shiny tag.
    c.polygon([(404, 520), (620, 520), (600, 576), (424, 576)], RED)
    c.polygon([(404, 520), (620, 520), (614, 544), (410, 544)], (222, 84, 76))
    c.disc(512, 584, 24, (176, 128, 40))
    c.disc(512, 584, 19, (244, 196, 84))
    c.disc(512, 584, 6, (176, 128, 40))
    # Ears first so the head overlaps their tops.
    for ex, flip in ((338, 1), (686, -1)):
        c.rellipse(ex, 428, 66, 152, flip * 14, (128, 74, 32))
        c.rellipse(ex, 424, 56, 142, flip * 14, EAR)
        c.rellipse(ex + flip * 6, 452, 34, 104, flip * 14, (196, 132, 66))
        for i in range(4):  # wavy ear fur
            y = 348 + i * 52
            c.curve((ex - 30, y), (ex, y + 30), (ex + 30, y + 30), (ex + 34, y + 4),
                    6, (128, 74, 32))
    # Head, held high.
    c.ellipse(512, 388, 192, 172, GOLD_D)
    c.ellipse(512, 382, 184, 165, GOLD)
    c.blob(512, 330, 150, 104, 0.04, 13, GOLD_L)      # forehead sheen
    for sx, flip in ((356, -1), (668, 1)):            # cheek ruffs
        pts = [(sx, 420), (sx + flip * 44, 470), (sx + flip * 6, 486),
               (sx + flip * 40, 534), (sx - flip * 8, 540), (sx - flip * 20, 470)]
        c.polygon(pts, GOLD)
    tuft = [(452, 238), (478, 196), (500, 232), (524, 190), (544, 230),
            (572, 202), (574, 244), (512, 226)]
    c.polygon(tuft, GOLD)
    c.polyline(tuft, 6, GOLD_D)
    # Muzzle, nose, and a very small, very innocent smile.
    c.ellipse(512, 478, 112, 82, (232, 208, 168))
    c.ellipse(512, 472, 104, 76, CREAM)
    c.ellipse(512, 440, 46, 31, (36, 26, 24))
    c.ellipse(496, 430, 15, 9, (120, 104, 100))
    c.line(512, 468, 512, 494, 7, INK)
    c.curve((512, 494), (486, 516), (452, 514), (438, 492), 7, INK)
    c.curve((512, 494), (540, 518), (578, 514), (590, 490), 7, INK)
    for dx, dy in ((-52, 478), (-38, 492), (52, 478), (38, 492)):  # whisker dots
        c.disc(512 + dx, dy, 3, (196, 164, 128))
    c.ellipse(392, 478, 30, 17, PINK)                 # blush: caught, but cute
    c.ellipse(632, 478, 30, 17, PINK)
    # Eyes sliding sideways toward the wreckage. Who, me?
    for ex in (436, 588):
        c.ellipse(ex, 372, 37, 42, (255, 255, 255))
        c.disc(ex + 17, 364, 19, (74, 44, 26))
        c.disc(ex + 19, 366, 12, (30, 20, 16))
        c.disc(ex + 24, 357, 6, (255, 255, 255))
        c.curve((ex - 38, 362), (ex - 14, 330), (ex + 24, 328), (ex + 40, 356), 8, INK)
    c.curve((392, 310), (424, 290), (462, 290), (484, 306), 10, EAR)   # raised brows
    c.curve((540, 306), (562, 290), (600, 290), (632, 310), 10, EAR)


def fluff_storm(c):
    rng = random.Random(48346)
    # Big airborne clouds framing the suspect.
    for cx, cy, r, seed in ((150, 300, 66, 61), (884, 286, 72, 67),
                            (96, 620, 58, 71), (932, 648, 62, 73),
                            (352, 116, 40, 79), (676, 108, 38, 83),
                            (512, 96, 46, 89)):
        puff(c, cx, cy, r, seed)
    # Evidence worn with pride: a fluff wig, an ear decoration, a nose dot.
    puff(c, 452, 222, 62, 97)
    puff(c, 548, 206, 48, 101)
    puff(c, 688, 372, 40, 103)
    puff(c, 332, 520, 36, 107)
    fluff_bit(c, 560, 446, 15, 109)
    fluff_bit(c, 470, 566, 17, 113)
    # Piles on the floor and a fluffy paw-print trail of guilt.
    puff(c, 176, 852, 74, 127)
    puff(c, 856, 838, 80, 131)
    puff(c, 300, 916, 52, 137)
    puff(c, 736, 922, 56, 139)
    paw_print(c, 356, 912, 22, -18)
    paw_print(c, 668, 912, 22, 18)
    # Small bits still drifting down everywhere.
    for i in range(46):
        x = rng.uniform(36, 988)
        y = rng.uniform(40, 900)
        if 330 < x < 694 and 210 < y < 580:
            continue  # keep the face clear
        fluff_bit(c, x, y, rng.uniform(9, 22), 1000 + i)


def caption(c):
    c.rrect(104, 930, 920, 992, 30, INK)
    c.rrect(112, 936, 912, 986, 26, (252, 244, 222))
    c.text("IT WAS LIKE THAT WHEN I GOT HERE.", 512, 962, 4.6, 6.5, INK)


def downsample(buf):
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        r0 = (2 * y) * S * 3
        r1 = r0 + S * 3
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    c = Canvas()
    room(c)
    sofa(c)
    dog(c)
    fluff_storm(c)
    caption(c)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample(c.buf))


if __name__ == "__main__":
    main()

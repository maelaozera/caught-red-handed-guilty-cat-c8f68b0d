#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Draws one flat-colour cartoon with the standard library only:
a very guilty orange cat, one paw still raised beside a freshly
toppled mug, coffee everywhere, insisting it was already like that.
Rendered at 2x and box-downsampled for smooth edges, then written
as a PNG with a small hand-rolled encoder.
"""

import math
import os
import struct
import sys
import zlib

W = 960
H = 960
SS = 2  # supersampling factor

# Palette (flat colours keep the PNG small)
INK = (74, 44, 32)
WALL = (247, 231, 199)
WALL_SHADE = (238, 216, 178)
TABLE = (176, 118, 70)
TABLE_DARK = (146, 94, 52)
TABLE_EDGE = (199, 143, 92)
RUG = (94, 143, 138)
RUG_DARK = (74, 120, 116)
ORANGE = (243, 156, 66)
ORANGE_DARK = (214, 116, 40)
CREAM = (255, 243, 222)
PINK = (244, 143, 151)
PINK_DARK = (222, 104, 118)
RED = (205, 62, 58)
RED_DARK = (166, 42, 42)
COFFEE = (96, 54, 30)
COFFEE_LIGHT = (140, 88, 50)
WHITE = (255, 255, 255)
BLACK = (38, 28, 26)
BLUE = (116, 184, 222)
GREY = (178, 170, 158)


class Canvas:
    def __init__(self, width, height, colour):
        self.w = width * SS
        self.h = height * SS
        self.px = bytearray(bytes(colour) * (self.w * self.h))

    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, int(x0 * SS), int(x1 * SS) - 1, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        top = int((cy - ry) * SS)
        bottom = int((cy + ry) * SS)
        for y in range(top, bottom + 1):
            t = ((y / SS) - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self._span(y, int((cx - half) * SS), int((cx + half) * SS), colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def rotated_ellipse(self, cx, cy, rx, ry, degrees, colour):
        ang = math.radians(degrees)
        ca, sa = math.cos(ang), math.sin(ang)
        reach = max(rx, ry)
        x_lo, x_hi = int((cx - reach) * SS), int((cx + reach) * SS)
        y_lo, y_hi = int((cy - reach) * SS), int((cy + reach) * SS)
        for y in range(y_lo, y_hi + 1):
            dy = y / SS - cy
            run_start = None
            for x in range(x_lo, x_hi + 1):
                dx = x / SS - cx
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                inside = u * u + v * v <= 1
                if inside and run_start is None:
                    run_start = x
                if not inside and run_start is not None:
                    self._span(y, run_start, x - 1, colour)
                    run_start = None
            if run_start is not None:
                self._span(y, run_start, x_hi, colour)

    def polygon(self, points, colour):
        ys = [p[1] for p in points]
        top, bottom = int(min(ys) * SS), int(max(ys) * SS)
        n = len(points)
        for y in range(top, bottom + 1):
            fy = y / SS
            nodes = []
            for i in range(n):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % n]
                if (y1 <= fy < y2) or (y2 <= fy < y1):
                    nodes.append(x1 + (fy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i] * SS), int(nodes[i + 1] * SS), colour)

    def line(self, x1, y1, x2, y2, width, colour):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist * SS / max(1.0, width * 0.4)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, colour)

    def polyline(self, points, width, colour):
        for i in range(len(points) - 1):
            self.line(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1], width, colour)

    def arc(self, cx, cy, r, start_deg, end_deg, width, colour):
        sweep = end_deg - start_deg
        steps = max(4, int(abs(sweep) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(start_deg + sweep * i / steps)
            pt = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], pt[0], pt[1], width, colour)
            prev = pt

    def ellipse_outline(self, cx, cy, rx, ry, width, colour):
        steps = max(24, int((rx + ry) * 0.9))
        prev = None
        first = None
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if first is None:
                first = pt
            if prev is not None:
                self.line(prev[0], prev[1], pt[0], pt[1], width, colour)
            prev = pt

    def rounded_rect(self, x0, y0, x1, y1, r, colour):
        self.rect(x0 + r, y0, x1 - r, y1, colour)
        self.rect(x0, y0 + r, x1, y1 - r, colour)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, colour)

    def downsample(self):
        out_w, out_h = self.w // SS, self.h // SS
        out = bytearray(out_w * out_h * 3)
        src = self.px
        stride = self.w * 3
        for y in range(out_h):
            row0 = (2 * y) * stride
            row1 = row0 + stride
            dst = y * out_w * 3
            for x in range(out_w):
                i = x * 6
                j = dst + x * 3
                out[j] = (src[row0 + i] + src[row0 + i + 3] +
                          src[row1 + i] + src[row1 + i + 3]) >> 2
                out[j + 1] = (src[row0 + i + 1] + src[row0 + i + 4] +
                              src[row1 + i + 1] + src[row1 + i + 4]) >> 2
                out[j + 2] = (src[row0 + i + 2] + src[row0 + i + 5] +
                              src[row1 + i + 2] + src[row1 + i + 5]) >> 2
        return out_w, out_h, out


# Tiny 5x7 bitmap font, just the glyphs the caption needs.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_text(cv, text, cx, y, scale, colour):
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + col_i * scale, y + row_i * scale,
                            x + (col_i + 1) * scale, y + (row_i + 1) * scale,
                            colour)
        x += 6 * scale


def paw_print(cv, cx, cy, size, colour, angle=0):
    cv.rotated_ellipse(cx, cy, size, size * 0.8, angle, colour)
    for dx, dy in ((-1.05, -0.85), (-0.38, -1.2), (0.38, -1.2), (1.05, -0.85)):
        a = math.radians(angle)
        ox = dx * size * math.cos(a) - dy * size * math.sin(a)
        oy = dx * size * math.sin(a) + dy * size * math.cos(a)
        cv.ellipse(cx + ox, cy + oy, size * 0.42, size * 0.55, colour)


def sweat_drop(cv, cx, cy, size):
    cv.polygon([(cx, cy - size * 1.7), (cx - size * 0.72, cy + size * 0.25),
                (cx + size * 0.72, cy + size * 0.25)], BLUE)
    cv.circle(cx, cy + size * 0.3, size * 0.72, BLUE)
    cv.circle(cx - size * 0.25, cy + size * 0.1, size * 0.2, WHITE)


def draw_scene(cv):
    # --- room: wall, crooked picture, table ---
    cv.rect(0, 0, W, 660, WALL)
    for x in range(60, W, 120):
        cv.rect(x, 0, x + 26, 660, WALL_SHADE)
    # picture knocked crooked, same culprit
    cv.polygon([(58, 92), (252, 58), (282, 224), (88, 258)], INK)
    cv.polygon([(74, 102), (240, 74), (264, 212), (98, 240)], CREAM)
    cv.ellipse(172, 158, 52, 26, BLUE)
    cv.polygon([(218, 158), (248, 132), (248, 184)], BLUE)
    cv.circle(146, 150, 6, INK)
    # table
    cv.rect(0, 660, W, 700, TABLE_EDGE)
    cv.rect(0, 700, W, H, TABLE)
    for y in (762, 832, 902):
        cv.rect(0, y, W, y + 5, TABLE_DARK)
    # rug / mat under the crime scene
    cv.ellipse(470, 852, 430, 86, RUG_DARK)
    cv.ellipse(470, 846, 416, 78, RUG)

    # --- coffee spill (under mug and cat feet) ---
    cv.ellipse(782, 862, 168, 46, COFFEE)
    cv.ellipse(660, 842, 96, 34, COFFEE)
    cv.ellipse(872, 830, 84, 30, COFFEE)
    cv.ellipse(760, 850, 90, 20, COFFEE_LIGHT)
    cv.ellipse(700, 838, 44, 11, COFFEE_LIGHT)
    for cx, cy, r in ((596, 872, 13), (624, 820, 9), (930, 884, 15),
                      (908, 800, 8), (566, 838, 7), (952, 842, 9)):
        cv.circle(cx, cy, r, COFFEE)
    # (foreground coffee paw prints are drawn later, over the rug)

    # --- tail curled round the front, tip twitching ---
    tail = [(238, 800), (168, 838), (168, 892), (258, 916), (372, 908)]
    cv.polyline(tail, 58, INK)
    cv.polyline(tail, 44, ORANGE)
    cv.line(196, 872, 214, 902, 15, ORANGE_DARK)
    cv.line(262, 898, 274, 924, 15, ORANGE_DARK)
    cv.circle(386, 906, 25, CREAM)

    # --- body ---
    cv.ellipse(405, 700, 238, 218, INK)
    cv.ellipse(405, 700, 224, 204, ORANGE)
    cv.ellipse(228, 782, 86, 104, INK)
    cv.ellipse(228, 782, 74, 92, ORANGE)
    cv.ellipse(582, 782, 86, 104, INK)
    cv.ellipse(582, 782, 74, 92, ORANGE)
    cv.ellipse(405, 748, 132, 148, CREAM)
    for x0, y0, x1, y1 in ((212, 640, 262, 664), (204, 706, 256, 726),
                           (598, 640, 548, 664), (606, 706, 554, 726)):
        cv.line(x0, y0, x1, y1, 17, ORANGE_DARK)
    # front feet
    for cx in (302, 508):
        cv.ellipse(cx, 892, 72, 40, INK)
        cv.ellipse(cx, 890, 60, 31, CREAM)
        cv.line(cx - 22, 872, cx - 22, 894, 6, INK)
        cv.line(cx + 22, 872, cx + 22, 894, 6, INK)

    # --- raised paw: still hovering by the mug, coffee on it ---
    cv.line(548, 632, 664, 540, 86, INK)
    cv.line(548, 632, 664, 540, 68, ORANGE)
    cv.rotated_ellipse(684, 522, 58, 50, -32, INK)
    cv.rotated_ellipse(684, 522, 47, 40, -32, ORANGE)
    for dx, dy in ((-30, -26), (0, -38), (30, -26)):
        cv.ellipse(684 + dx, 522 + dy, 13, 16, PINK)
    cv.ellipse(684, 534, 24, 18, PINK)
    cv.ellipse(706, 556, 20, 13, COFFEE)  # coffee on the guilty paw
    cv.polygon([(712, 578), (702, 602), (722, 602)], COFFEE)
    cv.circle(712, 604, 10, COFFEE)

    # --- paw pressed to chest: "who, me?" ---
    cv.line(318, 648, 392, 706, 80, INK)
    cv.line(318, 648, 392, 706, 62, ORANGE)
    cv.rotated_ellipse(404, 716, 46, 40, 24, INK)
    cv.rotated_ellipse(404, 716, 36, 31, 24, CREAM)
    cv.line(388, 694, 384, 716, 6, INK)
    cv.line(412, 692, 412, 716, 6, INK)

    # --- ears flattened sideways in shame ---
    cv.polygon([(268, 268), (118, 330), (196, 452), (300, 410)], INK)
    cv.polygon([(262, 290), (152, 338), (206, 428), (288, 396)], ORANGE)
    cv.polygon([(248, 322), (186, 348), (216, 404)], PINK)
    cv.polygon([(542, 268), (692, 330), (614, 452), (510, 410)], INK)
    cv.polygon([(548, 290), (658, 338), (604, 428), (522, 396)], ORANGE)
    cv.polygon([(562, 322), (624, 348), (594, 404)], PINK)

    # --- head ---
    cv.ellipse(405, 392, 228, 198, INK)
    cv.ellipse(405, 392, 214, 184, ORANGE)
    cv.polygon([(200, 452), (150, 520), (238, 540)], ORANGE)
    cv.polygon([(610, 452), (660, 520), (572, 540)], ORANGE)
    for x in (356, 405, 454):
        cv.line(x, 226, x, 272, 18, ORANGE_DARK)
    cv.ellipse(262, 486, 42, 24, PINK)
    cv.ellipse(548, 486, 42, 24, PINK)
    # cream muzzle
    cv.ellipse(405, 488, 128, 84, CREAM)

    # worried raised brows, inner ends up
    cv.line(262, 306, 352, 272, 17, INK)
    cv.line(548, 306, 458, 272, 17, INK)

    # huge eyes, pupils darting away from the mug (to the left)
    for cx in (318, 492):
        cv.ellipse(cx, 384, 56, 66, INK)
        cv.ellipse(cx, 384, 48, 58, WHITE)
        cv.ellipse(cx - 26, 362, 21, 29, BLACK)
        cv.circle(cx - 33, 350, 8, WHITE)
        cv.circle(cx - 16, 376, 4, WHITE)

    # nose and tight wavy guilty mouth
    cv.polygon([(378, 456), (432, 456), (405, 486)], PINK_DARK)
    cv.line(405, 486, 405, 502, 7, INK)
    cv.polyline([(352, 522), (378, 508), (405, 522), (432, 508), (458, 522)],
                9, INK)
    # drooping whiskers
    for x1, y1, x2, y2 in ((292, 478, 168, 462), (292, 504, 176, 522),
                           (298, 528, 206, 574), (518, 478, 642, 462),
                           (518, 504, 634, 522), (512, 528, 604, 574)):
        cv.line(x1, y1, x2, y2, 6, INK)

    # sweat drops flying off
    sweat_drop(cv, 150, 252, 26)
    sweat_drop(cv, 664, 238, 22)
    sweat_drop(cv, 612, 168, 16)

    # --- toppled mug, mouth down-right, coffee pouring out ---
    # body as a fat capsule from base to mouth
    cv.line(692, 700, 812, 772, 168, INK)
    cv.line(692, 700, 812, 772, 150, RED)
    cv.line(700, 662, 800, 724, 26, RED_DARK)
    # handle loop sticking up, drawn over the body so it reads clearly
    cv.arc(738, 660, 58, 185, 400, 36, INK)
    cv.arc(738, 660, 58, 185, 400, 21, RED)
    # paw-print logo on the side
    paw_print(cv, 742, 736, 21, CREAM, angle=30)
    # solid base disc (clearly not a second opening)
    cv.rotated_ellipse(686, 696, 28, 70, 59, INK)
    cv.rotated_ellipse(686, 696, 19, 60, 59, RED)
    # open mouth with coffee inside
    cv.rotated_ellipse(824, 778, 42, 76, 59, INK)
    cv.rotated_ellipse(824, 778, 34, 67, 59, CREAM)
    cv.rotated_ellipse(830, 784, 25, 56, 59, COFFEE)
    # narrow stream from mouth to puddle
    cv.polygon([(850, 820), (872, 820), (884, 868), (840, 868)], COFFEE)
    cv.polygon([(858, 824), (866, 824), (872, 862), (854, 862)], COFFEE_LIGHT)
    # coffee paw prints in the foreground, sneaking away from the puddle
    paw_print(cv, 668, 916, 14, COFFEE, angle=-28)
    paw_print(cv, 590, 938, 13, COFFEE, angle=-28)

    # --- speech bubble: the alibi ---
    cv.polygon([(520, 178), (462, 292), (606, 186)], INK)
    cv.polygon([(528, 172), (480, 278), (598, 178)], WHITE)
    cv.rounded_rect(448, 28, 946, 192, 52, INK)
    cv.rounded_rect(458, 38, 936, 182, 44, WHITE)
    draw_text(cv, "IT WAS LIKE THAT", 697, 62, 5, INK)
    draw_text(cv, "WHEN I GOT HERE.", 697, 118, 5, INK)


def write_png(path, width, height, pixels):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main(argv):
    canvas = Canvas(W, H, WALL)
    draw_scene(canvas)
    width, height, pixels = canvas.downsample()
    if len(argv) > 1:
        write_png(argv[1], width, height, pixels)
        return 0
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", width, height, pixels)
    except OSError:
        write_png("entry.png", width, height, pixels)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

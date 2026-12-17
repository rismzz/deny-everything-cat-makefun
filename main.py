#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Stdlib-only programmatic illustration: an orange tabby caught sitting on a
keyboard, one paw still on the keys, the other raised in denial, gibberish
glowing on the monitor behind it. Writes a 1024x1024 PNG to
/output/entry.png (falling back to ./entry.png locally).

Rendering: a tiny scanline rasterizer (ellipses, polygons, rounded rects,
capsule strokes, a hand-made 5x7 bitmap font) at 2x supersampling, then a
box downsample and a hand-written PNG encoder (zlib + struct).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def _span(y, x0, x1, rgb):
    """Fill one supersampled scanline span [x0, x1)."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW, x1)
    if x1 <= x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0) * 3] = bytes(rgb) * (x1 - x0)


def rect(x0, y0, x1, y1, rgb):
    for y in range(int(y0 * SS), int(y1 * SS)):
        _span(y, int(x0 * SS), int(x1 * SS), rgb)


def ellipse(cx, cy, rx, ry, rgb):
    y_lo, y_hi = int((cy - ry) * SS), int((cy + ry) * SS)
    for y in range(y_lo, y_hi):
        t = ((y / SS) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, int((cx - dx) * SS), int((cx + dx) * SS), rgb)


def rrect(x0, y0, x1, y1, r, rgb):
    rect(x0 + r, y0, x1 - r, y1, rgb)
    rect(x0, y0 + r, x1, y1 - r, rgb)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, rgb)


def polygon(pts, rgb):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys) * SS), int(max(ys) * SS)):
        yy = y / SS
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i] * SS), int(xs[i + 1] * SS), rgb)


def capsule(x1, y1, x2, y2, r, rgb):
    """Thick line with round caps (distance test inside its bbox)."""
    lo_x, hi_x = int((min(x1, x2) - r) * SS), int((max(x1, x2) + r) * SS)
    lo_y, hi_y = int((min(y1, y2) - r) * SS), int((max(y1, y2) + r) * SS)
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(lo_y, hi_y):
        yy = y / SS
        run_start = None
        for x in range(lo_x, hi_x + 1):
            xx = x / SS
            t = max(0.0, min(1.0, ((xx - x1) * dx + (yy - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            inside = (xx - px) ** 2 + (yy - py) ** 2 <= r * r
            if inside and run_start is None:
                run_start = x
            elif not inside and run_start is not None:
                _span(y, run_start, x, rgb)
                run_start = None
        if run_start is not None:
            _span(y, run_start, hi_x + 1, rgb)


# --- 5x7 bitmap font (rows top to bottom, '#' = ink) -----------------------
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': ".###./..#../..#../..#../..#../..#../.###.",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    'Z': "#####/....#/...#./..#../.#.../#..../#####",
    ';': "...../..#../..#../...../..#../..#../.#...",
    ',': "...../...../...../...../..#../..#../.#...",
    '.': "...../...../...../...../...../..#../..#..",
    '/': "....#/....#/...#./..#../.#.../#..../#....",
    '[': "..###/..#../..#../..#../..#../..#../..###",
    ']': ".###./..#../..#../..#../..#../..#../.###.",
    "'": "..#../..#../.#.../...../...../...../.....",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    ' ': "...../...../...../...../...../...../.....",
}


def text(x, y, s, px, rgb, tracking=None):
    """Draw uppercase text; px = size of one font pixel, returns end x."""
    step = 5 * px + (tracking if tracking is not None else px * 1.6)
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split('/')
        for row_i, row in enumerate(glyph):
            for col_i, cell in enumerate(row):
                if cell == '#':
                    rect(x + col_i * px, y + row_i * px,
                         x + (col_i + 1) * px, y + (row_i + 1) * px, rgb)
        x += step
    return x


# --- palette ----------------------------------------------------------------
BG_TOP = (27, 34, 64)
BG_BOT = (13, 16, 38)
GLOW = (38, 52, 92)
DESK = (74, 50, 38)
DESK_EDGE = (96, 66, 48)
BEZEL = (34, 38, 47)
SCREEN = (201, 242, 247)
SCREEN_BAR = (168, 220, 232)
INK = (20, 50, 74)
RED = (214, 48, 49)
ORANGE = (245, 155, 60)
ORANGE_D = (217, 116, 32)
CREAM = (255, 240, 214)
PINK = (244, 143, 160)
DARK = (43, 32, 28)
WHITE = (255, 255, 255)
KEY = (232, 236, 243)
KEY_SH = (150, 158, 175)
KB_BASE = (46, 52, 66)
YELLOW = (255, 209, 61)
BLUE_DROP = (110, 193, 228)


def draw():
    # room: vertical gradient + soft glow behind the monitor
    for y in range(H):
        t = y / H
        rgb = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t)
                    for i in range(3))
        rect(0, y, W, y + 1, rgb)
    ellipse(730, 280, 420, 320, GLOW)
    ellipse(730, 280, 330, 250, (45, 62, 108))

    # desk
    rect(0, 900, W, H, DESK)
    rect(0, 900, W, 916, DESK_EDGE)

    # --- monitor ------------------------------------------------------------
    rrect(470, 58, 986, 502, 30, BEZEL)
    rrect(498, 86, 958, 450, 14, SCREEN)
    rect(498, 86, 958, 126, SCREEN_BAR)          # window title bar
    for i, c in enumerate((RED, YELLOW, (74, 199, 120))):
        ellipse(528 + i * 34, 106, 10, 10, c)
    text(640, 94, "UNTITLED.TXT", 3.4, INK)
    # gibberish the cat just typed (kept clear of the cat's head)
    text(566, 146, "ASDFGHJKL;;;;", 4.6, INK)
    text(566, 204, "QWERTYUIOP[]", 4.6, INK)
    text(566, 262, "ZXCVBNM,./;;", 4.6, INK)
    rect(566, 322, 934, 328, SCREEN_BAR)
    text(592, 344, "IT WASN'T ME", 4.4, RED)
    # stand
    polygon([(690, 502), (770, 502), (800, 620), (660, 620)], BEZEL)
    rrect(610, 612, 850, 640, 12, BEZEL)

    # --- keyboard (perspective trapezoid, cat sits on its left half) -------
    polygon([(52, 986), (140, 784), (884, 784), (990, 986)], KB_BASE)
    rows = [(802, 34), (848, 36), (896, 38)]
    for r_i, (ky, kh) in enumerate(rows):
        inset = 128 - r_i * 26
        kx = inset
        while kx < 900 - r_i * 8:
            kw = 56
            rrect(kx, ky + 5, kx + kw, ky + kh + 5, 8, KEY_SH)
            rrect(kx, ky, kx + kw, ky + kh, 8, KEY)
            kx += kw + 12
    rrect(330, 954, 700, 982, 9, KEY_SH)         # spacebar shadow
    rrect(330, 948, 700, 978, 9, KEY)

    # --- cat body sitting on the keyboard -----------------------------------
    ellipse(348, 768, 272, 214, ORANGE)
    ellipse(348, 812, 168, 150, CREAM)           # belly
    for sx, sy in ((150, 700), (132, 772), (548, 706), (562, 778)):
        capsule(sx, sy, sx + 44, sy + 16, 11, ORANGE_D)   # body stripes
    # haunch + hind paw poking out left, on the keys
    ellipse(150, 892, 104, 72, ORANGE)
    ellipse(118, 940, 84, 40, CREAM)
    for tx in (76, 112, 148):
        capsule(tx, 918, tx, 946, 5, ORANGE_D)

    # tail wrapped around the front, over the spacebar
    for (x1, y1, x2, y2) in ((210, 936, 370, 964), (370, 964, 545, 958),
                             (545, 958, 648, 924)):
        capsule(x1, y1, x2, y2, 29, ORANGE)
    for tx in (310, 430, 545):
        capsule(tx, 934, tx + 14, 978, 10, ORANGE_D)   # tail stripes
    ellipse(664, 916, 34, 30, CREAM)             # tail tip

    # raised paw: "stop — wasn't me" gesture, clear of the head
    polygon([(104, 540), (228, 648), (176, 748), (84, 660)], ORANGE)
    capsule(190, 730, 96, 566, 52, ORANGE)
    ellipse(88, 512, 60, 70, CREAM)
    ellipse(88, 530, 27, 23, PINK)               # main pad
    for tx, ty in ((50, 480), (78, 462), (108, 462), (134, 482)):
        ellipse(tx, ty, 13, 16, PINK)            # toe beans

    # --- head ---------------------------------------------------------------
    polygon([(168, 330), (196, 128), (330, 238)], ORANGE)    # left ear
    polygon([(528, 330), (500, 128), (366, 238)], ORANGE)    # right ear
    polygon([(200, 300), (214, 182), (296, 244)], PINK)
    polygon([(496, 300), (482, 182), (400, 244)], PINK)
    ellipse(348, 428, 238, 226, ORANGE)
    # forehead + cheek stripes
    for sx in (288, 348, 408):
        capsule(sx, 216, sx, 272, 12, ORANGE_D)
    for sx, sy, ex in ((128, 430, 196), (132, 492, 198),
                       (568, 430, 500), (564, 492, 498)):
        capsule(sx, sy, ex, sy + 10, 10, ORANGE_D)
    # muzzle
    ellipse(348, 540, 136, 88, CREAM)
    polygon([(322, 498), (374, 498), (348, 528)], PINK)      # nose
    ellipse(348, 578, 17, 22, DARK)              # tiny caught "o" mouth
    capsule(348, 528, 348, 552, 5, DARK)
    # huge innocent eyes staring at the camera
    for ex in (252, 444):
        ellipse(ex, 404, 64, 80, WHITE)
        ellipse(ex, 398, 34, 46, (74, 160, 90))  # iris
        ellipse(ex, 398, 17, 30, DARK)           # pupil
        ellipse(ex - 12, 376, 11, 14, WHITE)     # highlight
        ellipse(ex + 14, 424, 6, 8, WHITE)
    # pleading brows: high arcs, inner ends raised highest
    capsule(198, 302, 248, 276, 10, DARK)
    capsule(248, 276, 300, 292, 10, DARK)
    capsule(498, 302, 448, 276, 10, DARK)
    capsule(448, 276, 396, 292, 10, DARK)
    # whiskers
    for (x1, y1, x2, y2) in ((238, 516, 96, 492), (238, 544, 100, 552),
                             (458, 516, 600, 492), (458, 544, 596, 552)):
        capsule(x1, y1, x2, y2, 4, WHITE)
    # blush
    ellipse(176, 516, 34, 20, PINK)
    ellipse(520, 516, 34, 20, PINK)

    # --- paw planted on the keys (the smoking gun) --------------------------
    capsule(512, 724, 686, 836, 48, ORANGE)
    ellipse(726, 862, 82, 54, CREAM)
    for tx in (676, 716, 756):
        capsule(tx, 828, tx, 866, 6, ORANGE_D)
    # keys squashed under the paw glow red; neighbours pop up
    rrect(640, 902, 706, 940, 8, RED)
    rrect(716, 902, 782, 940, 8, YELLOW)
    # motion arcs + flying keycaps
    for (x1, y1, x2, y2) in ((828, 800, 872, 772), (842, 846, 892, 836)):
        capsule(x1, y1, x2, y2, 7, YELLOW)
    polygon([(884, 700), (934, 716), (920, 764), (870, 748)], KEY)
    text(892, 720, "A", 3.6, INK)
    polygon([(606, 668), (648, 656), (658, 698), (616, 710)], KEY)
    text(622, 672, ";", 3.6, INK)

    # sweat drops: caught!
    for dx, dy, s in ((92, 238, 1.0), (158, 168, 0.75)):
        polygon([(dx, dy - 34 * s), (dx - 17 * s, dy + 12 * s),
                 (dx + 17 * s, dy + 12 * s)], BLUE_DROP)
        ellipse(dx, dy + 12 * s, 17 * s, 18 * s, BLUE_DROP)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * SW * 3
        r1 = (2 * y + 1) * SW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1]
                          + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2]
                          + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    rgb = downsample()
    path = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png(path, rgb)
    except OSError:
        path = os.path.join(os.getcwd(), "entry.png")
        size = write_png(path, rgb)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()

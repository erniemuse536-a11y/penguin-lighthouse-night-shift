#!/usr/bin/env python3
"""One picture: a penguin on the night shift at a tiny lighthouse.

Pure-stdlib raster painter. Draws the whole scene with scanline shapes at
2x supersampling, box-downsamples, and writes a single PNG (output.png)
into MAKEFUN_OUTPUT_DIR (or the current directory when run locally).
Deterministic: every star and wave comes from a fixed seed.
"""
import math
import os
import random
import struct
import zlib

W, H, SS = 1200, 900, 2
CW, CH = W * SS, H * SS
canvas = bytearray(CW * CH * 3)


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0))
    x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    r, g, b = color
    base = (y * CW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        canvas[base:base + n * 3] = bytes((r, g, b)) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        for i in range(base, base + n * 3, 3):
            canvas[i] = int(canvas[i] * ia + r * a)
            canvas[i + 1] = int(canvas[i + 1] * ia + g * a)
            canvas[i + 2] = int(canvas[i + 2] * ia + b * a)


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * SS), int(y1 * SS)):
        _span(y, x0 * SS, x1 * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, color, alpha)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], color, alpha)


def line(x1, y1, x2, y2, width, color, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(1.0, width / 3)))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, color, alpha)


def polyline(points, width, color, alpha=255):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=255):
    steps = 48
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, width, color, alpha)


def gradient(y0, y1, top, bottom):
    for y in range(int(y0), int(y1)):
        t = (y - y0) / max(1, y1 - y0)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        rect(0, y, W, y + 1, c)


def zzz(x, y, s, color):
    """A sleepy 'Z' drawn as three strokes, no font needed."""
    polyline([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], 5, color, 220)


def boat(cx, cy, s, hull, sail):
    # hull
    polygon([(cx - 70 * s, cy), (cx + 70 * s, cy), (cx + 48 * s, cy + 34 * s),
             (cx - 48 * s, cy + 34 * s)], hull)
    rect(cx - 70 * s, cy - 8 * s, cx + 70 * s, cy + 2 * s, (240, 220, 180))
    # mast and one sleepy sail
    line(cx, cy - 105 * s, cx, cy, 6 * s, (90, 60, 40))
    polygon([(cx + 6 * s, cy - 102 * s), (cx + 6 * s, cy - 12 * s),
             (cx + 58 * s, cy - 12 * s)], sail)
    polygon([(cx - 6 * s, cy - 92 * s), (cx - 6 * s, cy - 12 * s),
             (cx - 44 * s, cy - 12 * s)], tuple(min(255, c + 18) for c in sail))
    # closed eye + tiny smile on the sail: the boat itself is asleep
    arc(cx + 26 * s, cy - 52 * s, 11 * s, 7 * s, 0.15 * math.pi,
        0.85 * math.pi, 4 * s, (70, 60, 80))
    arc(cx + 26 * s, cy - 34 * s, 7 * s, 5 * s, 0.1 * math.pi,
        0.9 * math.pi, 3.5 * s, (70, 60, 80))
    # lantern at the stern
    ellipse(cx - 62 * s, cy - 22 * s, 7 * s, 9 * s, (255, 205, 110))
    ellipse(cx - 62 * s, cy - 22 * s, 16 * s, 16 * s, (255, 190, 90), 60)
    zzz(cx + 30 * s, cy - 140 * s, 20 * s, (200, 220, 255))
    zzz(cx + 58 * s, cy - 168 * s, 14 * s, (170, 200, 240))


def draw():
    rng = random.Random(20261227)
    # --- sky and sea -------------------------------------------------
    gradient(0, 625, (8, 22, 52), (38, 74, 116))
    gradient(625, H, (18, 58, 92), (7, 30, 58))
    for _ in range(190):
        x, y = rng.uniform(0, W), rng.uniform(0, 560)
        r = rng.choice((1.2, 1.6, 2.2, 3.0))
        ellipse(x, y, r, r, (235, 242, 255), rng.randint(90, 255))
    # crescent moon, top left, with a sleepy closed eye
    ellipse(150, 128, 58, 58, (250, 238, 200))
    ellipse(182, 112, 50, 50, (13, 32, 66))
    arc(128, 132, 13, 9, 0.15 * math.pi, 0.85 * math.pi, 5, (120, 105, 70))
    ellipse(150, 128, 86, 86, (250, 238, 200), 26)
    zzz(215, 70, 22, (190, 212, 250))

    # --- light beam (behind tower, over sky and sea) -----------------
    polygon([(452, 262), (1200, 150), (1200, 470), (452, 292)],
             (255, 190, 84), 104)
    polygon([(452, 268), (1200, 215), (1200, 405), (452, 288)],
             (255, 216, 128), 122)
    polygon([(408, 262), (0, 190), (0, 360), (408, 292)],
             (255, 214, 120), 34)

    # --- sleepy boats in the beam ------------------------------------
    boat(845, 690, 1.05, (150, 62, 52), (246, 238, 220))
    boat(1065, 768, 0.78, (52, 96, 120), (232, 240, 246))
    boat(672, 820, 0.6, (96, 74, 110), (240, 230, 214))

    # sea sparkle + warm reflection path under the beam
    for _ in range(150):
        x, y = rng.uniform(0, W), rng.uniform(640, 890)
        ln = rng.uniform(8, 34)
        warm = x > 520 and 640 < y < 840
        line(x, y, x + ln, y, 3,
             (255, 205, 120) if warm else (140, 190, 225),
             rng.randint(40, 130))

    # --- rocky islet --------------------------------------------------
    ellipse(400, 742, 300, 78, (38, 48, 66))
    ellipse(400, 722, 262, 66, (52, 64, 84))
    ellipse(255, 736, 90, 34, (62, 76, 98))
    ellipse(560, 730, 80, 30, (62, 76, 98))
    for x, y, rx in ((170, 772, 90), (420, 796, 130), (640, 768, 80)):
        arc(x, y, rx, 18, 0.05 * math.pi, 0.95 * math.pi, 5,
            (200, 228, 245), 150)

    # --- tiny lighthouse ----------------------------------------------
    # tapered tower, red and cream bands
    bands = [(300, 372), (372, 444), (444, 516), (516, 588), (588, 690)]
    for i, (yt, yb) in enumerate(bands):
        wt = 78 - (yt - 300) * 0.055
        wb = 78 - (yb - 300) * 0.055
        # width grows downward: recompute from base half-width 74 at y=690
        ht = 40 + (yt - 300) * (34 / 390)
        hb = 40 + (yb - 300) * (34 / 390)
        del wt, wb
        polygon([(452 - ht, yt), (452 + ht, yt), (452 + hb, yb),
                 (452 - hb, yb)],
                (214, 64, 58) if i % 2 == 0 else (248, 240, 224))
    # door + two round windows, one lit warm
    polygon([(432, 690), (432, 622), (452, 606), (472, 622), (472, 690)],
             (74, 48, 40))
    ellipse(452, 648, 5, 5, (255, 205, 110))
    ellipse(452, 552, 17, 17, (52, 66, 88))
    ellipse(452, 552, 12, 12, (255, 214, 130))
    ellipse(452, 408, 15, 15, (52, 66, 88))
    ellipse(452, 408, 10, 10, (150, 196, 228))
    # gallery, lamp room, roof
    rect(398, 292, 506, 306, (52, 60, 78))
    for gx in range(404, 504, 14):
        line(gx, 292, gx, 272, 4, (52, 60, 78))
    line(400, 272, 504, 272, 5, (52, 60, 78))
    rect(416, 226, 488, 294, (255, 222, 140))
    rect(416, 226, 488, 294, (255, 240, 190), 120)
    for gx in (434, 452, 470):
        line(gx, 226, gx, 294, 5, (70, 60, 70))
    ellipse(452, 260, 17, 24, (255, 252, 230))
    ellipse(452, 260, 66, 52, (255, 214, 120), 80)
    polygon([(404, 228), (500, 228), (452, 178)], (190, 52, 50))
    ellipse(452, 176, 9, 9, (255, 205, 110))
    # crank wheel low on the tower front: the lamp is penguin-powered
    ellipse(430, 618, 36, 36, (96, 70, 48))
    ellipse(430, 618, 28, 28, (248, 240, 224))
    for ang in (0.3, 1.35, 2.4, 3.45, 4.5, 5.55):
        line(430, 618, 430 + 32 * math.cos(ang), 618 + 32 * math.sin(ang),
             6, (96, 70, 48))
    ellipse(430, 618, 9, 9, (70, 50, 36))
    line(430, 618, 398, 652, 8, (70, 50, 36))
    ellipse(394, 656, 11, 11, (214, 64, 58))

    # --- the penguin keeper (nearly as tall as his lighthouse) --------
    # feet
    ellipse(228, 748, 42, 15, (245, 150, 52))
    ellipse(312, 748, 42, 15, (245, 150, 52))
    # body and belly
    ellipse(272, 572, 118, 182, (34, 42, 62))
    ellipse(272, 606, 80, 138, (250, 248, 242))
    # right flipper reaching across to the crank handle
    line(352, 596, 396, 650, 32, (34, 42, 62))
    ellipse(396, 652, 19, 16, (34, 42, 62))
    # left flipper out toward the mug of cocoa
    line(182, 566, 158, 618, 36, (34, 42, 62))
    # face: eyes shut in two sleepy curves, with little eye-bags below
    ellipse(232, 450, 30, 32, (255, 255, 255))
    ellipse(312, 450, 30, 32, (255, 255, 255))
    arc(232, 442, 19, 15, 0.1 * math.pi, 0.9 * math.pi, 7, (24, 28, 40))
    arc(312, 442, 19, 15, 0.1 * math.pi, 0.9 * math.pi, 7, (24, 28, 40))
    arc(232, 462, 14, 8, 0.15 * math.pi, 0.85 * math.pi, 4, (150, 160, 185))
    arc(312, 462, 14, 8, 0.15 * math.pi, 0.85 * math.pi, 4, (150, 160, 185))
    # rosy cheeks and beak
    ellipse(196, 496, 17, 11, (248, 160, 150), 170)
    ellipse(348, 496, 17, 11, (248, 160, 150), 170)
    polygon([(250, 482), (294, 482), (272, 506)], (245, 150, 52))
    arc(272, 508, 16, 9, 0.15 * math.pi, 0.85 * math.pi, 4, (150, 90, 40))
    # keeper cap with a tiny lamp badge
    ellipse(272, 386, 88, 48, (30, 52, 92))
    ellipse(272, 408, 104, 15, (22, 40, 74))
    ellipse(272, 372, 15, 15, (255, 214, 120))
    ellipse(272, 372, 8, 8, (255, 246, 210))
    # teal scarf low on the neck, tail fluttering toward the boats
    polygon([(336, 550), (404, 562), (398, 592), (344, 578)], (38, 150, 150))
    polygon([(404, 562), (424, 574), (398, 592)], (30, 128, 130))
    ellipse(272, 556, 86, 22, (38, 150, 150))
    # mug of cocoa tucked against his side, steam rising in soft waves
    rect(112, 600, 172, 662, (214, 64, 58))
    ellipse(142, 602, 30, 9, (120, 74, 48))
    ellipse(134, 600, 10, 5, (250, 244, 232))
    arc(180, 630, 15, 19, -0.5 * math.pi, 0.5 * math.pi, 8, (214, 64, 58))
    ellipse(168, 632, 17, 15, (34, 42, 62))
    for sx in (128, 152):
        pts = [(sx + 7 * math.sin(i * 1.1), 586 - i * 9) for i in range(8)]
        polyline(pts, 5, (230, 240, 250), 185)

    # --- alarm clock on the rock: 3 a.m., still on duty ---------------
    ellipse(566, 700, 13, 13, (214, 64, 58))
    ellipse(632, 700, 13, 13, (214, 64, 58))
    line(584, 742, 572, 768, 7, (70, 60, 70))
    line(614, 742, 626, 768, 7, (70, 60, 70))
    ellipse(599, 716, 40, 40, (52, 60, 78))
    ellipse(599, 716, 33, 33, (250, 246, 236))
    for ang in (0, 1.57, 3.14, 4.71):
        line(599 + 26 * math.cos(ang), 716 + 26 * math.sin(ang),
             599 + 31 * math.cos(ang), 716 + 31 * math.sin(ang),
             4, (70, 60, 80))
    line(599, 716, 599, 694, 6, (40, 44, 60))          # minute hand up
    line(599, 716, 621, 724, 6, (214, 64, 58))         # hour hand near 3
    ellipse(599, 716, 5, 5, (40, 44, 60))
    zzz(648, 640, 18, (190, 212, 250))


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        base = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = base + 3 * x
            for c in range(3):
                out[o + c] = (canvas[i0 + c] + canvas[i0 + 3 + c] +
                              canvas[i1 + c] + canvas[i1 + 3 + c]) // 4
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "."
    write_png(os.path.join(out_dir, "output.png"), downsample())
    print("wrote output.png (1200x900)")


if __name__ == "__main__":
    main()

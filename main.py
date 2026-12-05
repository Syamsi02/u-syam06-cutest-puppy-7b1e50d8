#!/usr/bin/env python3
"""Draw the Cutest Puppy — a cute puppy drawn entirely in code.

Pure Python standard library. Renders a front-facing cartoon puppy
(big round eyes, floppy ears, pink nose, little bow) at 2x resolution
and downsamples to a smooth 1024x1024 PNG at /output/entry.png.
No network, no randomness, no input files: fully deterministic.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024
SS = 2  # supersampling factor
SW = W * SS
SH = H * SS

# ---- palette (r, g, b) -------------------------------------------------
CREAM = (247, 227, 194)
CREAM_LIGHT = (255, 243, 223)
TAN = (222, 178, 128)
BROWN = (150, 102, 66)
BROWN_DARK = (122, 80, 50)
OUTLINE = (94, 60, 36)
EYE = (52, 32, 22)
PINK = (232, 130, 140)
PINK_SOFT = (244, 170, 170)
TONGUE = (238, 140, 150)
BOW = (214, 69, 80)
WHITE = (255, 255, 255)
BG_TOP = (255, 244, 226)
BG_BOT = (255, 231, 205)
SHADOW = (190, 150, 110)


class Canvas:
    """RGB pixel buffer with scanline shape fills."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def _row(self, y):
        return y * self.w * 3

    def hline(self, x0, x1, y, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = self._row(y) + x0 * 3
        self.buf[base:base + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def ellipse(self, cx, cy, rx, ry, color):
        """Filled axis-aligned ellipse (scanline)."""
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self.hline(int(cx - dx), int(cx + dx), y, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, points, color):
        """Filled polygon via scanline intersection."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        for y in range(int(max(0, min(ys))), int(min(self.h - 1, max(ys))) + 1):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            if len(xs) < 2:
                continue
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(int(xs[i]), int(xs[i + 1]), y, color)

    def rot_ellipse(self, cx, cy, rx, ry, deg, color, steps=72):
        """Filled ellipse rotated by deg degrees (polygon approx)."""
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(steps):
            t = 2 * math.pi * i / steps
            x = rx * math.cos(t)
            y = ry * math.sin(t)
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        self.polygon(pts, color)

    def line(self, x0, y0, x1, y1, color, width=1):
        """Bresenham line with round caps (small discs)."""
        dx = x1 - x0
        dy = y1 - y0
        steps = int(max(abs(dx), abs(dy))) + 1
        r = max(1, width // 2)
        for i in range(steps + 1):
            t = i / steps
            self.circle(int(x0 + dx * t), int(y0 + dy * t), r, color)

    def soft_ellipse(self, cx, cy, rx, ry, color, alpha):
        """Translucent ellipse (alpha 0..1) over existing pixels."""
        for y in range(int(cy - ry), int(cy + ry) + 1):
            if y < 0 or y >= self.h:
                continue
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            x0 = max(0, int(cx - dx))
            x1 = min(self.w - 1, int(cx + dx))
            base = self._row(y)
            for x in range(x0, x1 + 1):
                i = base + x * 3
                for c in range(3):
                    self.buf[i + c] = int(
                        self.buf[i + c] * (1 - alpha) + color[c] * alpha
                    )

    def heart(self, cx, cy, s, color):
        """Small heart from two circles + a triangle."""
        self.circle(cx - s // 2, cy - s // 4, s // 2, color)
        self.circle(cx + s // 2, cy - s // 4, s // 2, color)
        self.polygon(
            [(cx - s, cy - s // 4), (cx + s, cy - s // 4), (cx, cy + s)],
            color,
        )


def draw_puppy(cv):
    """Paint the puppy onto the (supersampled) canvas."""
    s = SS  # scale helper: all coords below are in final pixels * SS
    # -- background: vertical cream gradient ---------------------------
    for y in range(cv.h):
        t = y / max(1, cv.h - 1)
        r = int(BG_TOP[0] * (1 - t) + BG_BOT[0] * t)
        g = int(BG_TOP[1] * (1 - t) + BG_BOT[1] * t)
        b = int(BG_TOP[2] * (1 - t) + BG_BOT[2] * t)
        cv.hline(0, cv.w - 1, y, (r, g, b))
    # soft glow behind the puppy
    cv.soft_ellipse(512 * s, 470 * s, 430 * s, 400 * s, (255, 255, 255), 0.35)
    # polka dots (deterministic)
    dots = [
        (120, 130, 16), (880, 110, 14), (930, 300, 12), (90, 330, 13),
        (160, 880, 14), (880, 880, 16), (950, 620, 11), (70, 620, 12),
        (330, 90, 10), (690, 80, 11), (330, 940, 12), (700, 950, 10),
    ]
    for x, y, r in dots:
        cv.soft_ellipse(x * s, y * s, r * s, r * s, PINK_SOFT, 0.35)
    # little hearts floating
    cv.heart(815 * s, 210 * s, 26 * s, PINK_SOFT)
    cv.heart(185 * s, 250 * s, 20 * s, PINK_SOFT)
    cv.heart(880 * s, 700 * s, 18 * s, PINK_SOFT)

    # -- ground shadow ---------------------------------------------------
    cv.soft_ellipse(512 * s, 905 * s, 320 * s, 52 * s, SHADOW, 0.28)

    # -- body ------------------------------------------------------------
    cv.ellipse(512 * s, 805 * s, 218 * s, 138 * s, OUTLINE)
    cv.ellipse(512 * s, 805 * s, 210 * s, 130 * s, CREAM)
    # belly patch
    cv.ellipse(512 * s, 830 * s, 120 * s, 78 * s, CREAM_LIGHT)

    # -- ears (behind head) ----------------------------------------------
    for sign in (-1, 1):
        cx = 512 * s + sign * 268 * s
        # outline, then fill, then inner ear
        cv.rot_ellipse(cx, 480 * s, 102 * s, 200 * s, sign * -24, OUTLINE)
        cv.rot_ellipse(cx, 480 * s, 94 * s, 192 * s, sign * -24, BROWN)
        cv.rot_ellipse(cx, 510 * s, 58 * s, 130 * s, sign * -24, BROWN_DARK)

    # -- head --------------------------------------------------------------
    cv.ellipse(512 * s, 420 * s, 303 * s, 273 * s, OUTLINE)
    cv.ellipse(512 * s, 420 * s, 295 * s, 265 * s, CREAM)
    # tan patch over the left eye
    cv.rot_ellipse(392 * s, 388 * s, 102 * s, 108 * s, -12, TAN)

    # -- eyes --------------------------------------------------------------
    for ex in (400, 624):
        cv.circle(ex * s, 400 * s, 54 * s, OUTLINE)
        cv.circle(ex * s, 400 * s, 48 * s, EYE)
        cv.circle((ex - 16) * s, 382 * s, 17 * s, WHITE)
        cv.circle((ex + 20) * s, 420 * s, 7 * s, WHITE)
    # eyebrows (dark so they read on both cream and tan fur)
    cv.rot_ellipse(400 * s, 318 * s, 52 * s, 12 * s, -10, BROWN_DARK)
    cv.rot_ellipse(624 * s, 318 * s, 52 * s, 12 * s, 10, BROWN_DARK)

    # -- blush -------------------------------------------------------------
    cv.soft_ellipse(296 * s, 545 * s, 56 * s, 32 * s, PINK, 0.45)
    cv.soft_ellipse(728 * s, 545 * s, 56 * s, 32 * s, PINK, 0.45)

    # -- muzzle --------------------------------------------------------------
    cv.ellipse(512 * s, 560 * s, 158 * s, 100 * s, OUTLINE)
    cv.ellipse(512 * s, 560 * s, 150 * s, 92 * s, CREAM_LIGHT)
    # nose (rounded triangle)
    cv.polygon(
        [
            (512 * s - 52 * s, 505 * s),
            (512 * s + 52 * s, 505 * s),
            (512 * s, 562 * s),
        ],
        OUTLINE,
    )
    cv.ellipse(512 * s, 522 * s, 46 * s, 30 * s, (64, 38, 28))
    cv.circle(494 * s, 512 * s, 10 * s, WHITE)
    # mouth: two curves from the nose down
    cv.line(512 * s, 562 * s, 470 * s, 600 * s, OUTLINE, 7 * s)
    cv.line(470 * s, 600 * s, 448 * s, 592 * s, OUTLINE, 7 * s)
    cv.line(512 * s, 562 * s, 554 * s, 600 * s, OUTLINE, 7 * s)
    cv.line(554 * s, 600 * s, 576 * s, 592 * s, OUTLINE, 7 * s)
    # tongue peeking out
    cv.ellipse(512 * s, 648 * s, 46 * s, 58 * s, OUTLINE)
    cv.ellipse(512 * s, 646 * s, 40 * s, 52 * s, TONGUE)
    cv.line(512 * s, 616 * s, 512 * s, 690 * s, PINK, 4 * s)

    # -- whiskers ------------------------------------------------------------
    for sign in (-1, 1):
        base_x = 512 * s + sign * 140 * s
        for dy, tilt in ((-18, -14), (0, 0), (18, 14)):
            cv.line(
                base_x, (545 + dy) * s,
                base_x + sign * 95 * s, (545 + dy + tilt) * s,
                OUTLINE, 3 * s,
            )

    # -- front paws ------------------------------------------------------------
    for px in (430, 594):
        cv.ellipse(px * s, 840 * s, 92 * s, 60 * s, OUTLINE)
        cv.ellipse(px * s, 840 * s, 84 * s, 52 * s, CREAM)
        for toe in (-28, 0, 28):
            cv.line(
                (px + toe) * s, 806 * s,
                (px + toe) * s, 840 * s, OUTLINE, 4 * s,
            )

    # -- red bow on the right ear ---------------------------------------------
    bx, by = 762 * s, 292 * s
    cv.polygon(
        [(bx, by), (bx - 78 * s, by - 42 * s), (bx - 78 * s, by + 42 * s)],
        BOW,
    )
    cv.polygon(
        [(bx, by), (bx + 78 * s, by - 42 * s), (bx + 78 * s, by + 42 * s)],
        BOW,
    )
    cv.circle(bx, by, 22 * s, (178, 52, 62))
    cv.circle(bx, by, 14 * s, BOW)


def downsample(src, w, h, ss):
    """Box-average ss x ss blocks into a w x h RGB bytearray."""
    out = bytearray(w * h * 3)
    sw = w * ss
    for y in range(h):
        for x in range(w):
            r = g = b = 0
            for dy in range(ss):
                base = ((y * ss + dy) * sw + x * ss) * 3
                for dx in range(ss):
                    i = base + dx * 3
                    r += src[i]
                    g += src[i + 1]
                    b += src[i + 2]
            n = ss * ss
            o = (y * w + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return out


def write_png(path, rgb, w, h):
    """Encode RGB bytes as a PNG (filter 0 scanlines, zlib)."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    cv = Canvas(SW, SH)
    draw_puppy(cv)
    rgb = downsample(cv.buf, W, H, SS)
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", rgb, W, H)
    print(f"wrote /output/entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()

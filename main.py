#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown - pure standard library software renderer.

A ginger tabby kitten peeks out of a woven basket next to a red and a cream
yarn ball, lit by a warm window with bokeh.  Everything is drawn in code
(scanline math, procedural fur) and encoded with zlib/struct only.
Deterministic: fixed RNG seeds, no clocks.
"""
import os
import sys
import math
import zlib
import struct
import random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W = H = 1024
N = W * H
R = [0.0] * N
G = [0.0] * N
B = [0.0] * N
sqrt = math.sqrt
cos = math.cos
sin = math.sin


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def mix(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t)


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------- primitives
def ell(cx, cy, rx, ry, col, a=1.0, rot=0.0, soft=1.0):
    """Anti-aliased (optionally soft / rotated) ellipse; col may be a function
    of normalised coordinates returning (r,g,b) or (r,g,b,alpha)."""
    s = soft if soft > 1.0 else 1.0
    mr = rx if rx < ry else ry
    bx = rx + s
    by = ry + s
    cr = cos(rot)
    sr = sin(rot)
    ext = bx if bx > by else by
    isf = callable(col)
    if rot:
        top, bot = cy - ext, cy + ext
    else:
        top, bot = cy - by, cy + by
    for y in range(max(0, int(top)), min(H - 1, int(bot) + 1) + 1):
        dy = y + 0.5 - cy
        if rot:
            xs = int(cx - ext)
            xe = int(cx + ext) + 1
        else:
            t = 1.0 - (dy / by) ** 2
            if t <= 0:
                continue
            w = bx * sqrt(t)
            xs = int(cx - w)
            xe = int(cx + w) + 1
        if xs < 0:
            xs = 0
        if xe > W - 1:
            xe = W - 1
        base = y * W
        for x in range(xs, xe + 1):
            dx = x + 0.5 - cx
            if rot:
                u = (dx * cr + dy * sr) / rx
                v = (-dx * sr + dy * cr) / ry
            else:
                u = dx / rx
                v = dy / ry
            c = 0.5 - (sqrt(u * u + v * v) - 1.0) * mr / s
            if c <= 0:
                continue
            if c > 1:
                c = 1.0
            cc = col(u, v, x, y) if isf else col
            al = a * c
            if len(cc) == 4:
                al *= cc[3]
            i = base + x
            R[i] += (cc[0] - R[i]) * al
            G[i] += (cc[1] - G[i]) * al
            B[i] += (cc[2] - B[i]) * al


def poly(pts, col, a=1.0):
    ys = [p[1] for p in pts]
    ya = max(0, int(min(ys)))
    yb = min(H - 1, int(max(ys)))
    n = len(pts)
    isf = callable(col)
    for y in range(ya, yb + 1):
        yc = y + 0.5
        xs = []
        for k in range(n):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % n]
            if (y1 <= yc) != (y2 <= yc):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            xa, xb = xs[j], xs[j + 1]
            for x in range(max(0, int(xa)), min(W - 1, int(xb)) + 1):
                cov = min(x + 1, xb) - max(x, xa)
                if cov <= 0:
                    continue
                cc = col(x, y) if isf else col
                al = a * cov
                i = y * W + x
                R[i] += (cc[0] - R[i]) * al
                G[i] += (cc[1] - G[i]) * al
                B[i] += (cc[2] - B[i]) * al


def pip(pts, x, y):
    ins = False
    n = len(pts)
    for k in range(n):
        x1, y1 = pts[k]
        x2, y2 = pts[(k + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            ins = not ins
    return ins


def dot(cx, cy, r, col, a=1.0):
    for y in range(max(0, int(cy - r - 1)), min(H - 1, int(cy + r + 1)) + 1):
        dy = y + 0.5 - cy
        base = y * W
        for x in range(max(0, int(cx - r - 1)), min(W - 1, int(cx + r + 1)) + 1):
            dx = x + 0.5 - cx
            c = r + 0.5 - sqrt(dx * dx + dy * dy)
            if c <= 0:
                continue
            if c > 1:
                c = 1.0
            al = a * c
            i = base + x
            R[i] += (col[0] - R[i]) * al
            G[i] += (col[1] - G[i]) * al
            B[i] += (col[2] - B[i]) * al


def seg(x0, y0, x1, y1, r0, r1, col, a=1.0):
    ln = sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2)
    st = int(ln / 1.1) + 1
    for k in range(st + 1):
        t = k / st
        dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0 + (r1 - r0) * t, col, a)


def bez(p0, p1, p2, p3, t):
    u = 1 - t
    return (u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
            u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1])


def curve(p0, p1, p2, p3, r0, r1, col, a=1.0, steps=60):
    for k in range(steps + 1):
        t = k / steps
        x, y = bez(p0, p1, p2, p3, t)
        dot(x, y, r0 + (r1 - r0) * t, col, a)


def fur(cx, cy, rx, ry, n, colfn, rng, l0, l1, ox, oy, avoid=(), spread=0.6,
        th=0.85, a=0.85, over=1.0, lo=0.8, hi=1.25):
    for _ in range(n):
        ang = rng.random() * 6.2832
        rr = sqrt(rng.random()) * over
        u = cos(ang) * rr
        v = sin(ang) * rr
        x = cx + u * rx
        y = cy + v * ry
        skip = False
        for (ex, ey, e1, e2) in avoid:
            if ((x - ex) / e1) ** 2 + ((y - ey) / e2) ** 2 < 1:
                skip = True
                break
        if skip:
            continue
        da = math.atan2(y - oy, x - ox) + (rng.random() - 0.5) * spread
        ln = l0 + rng.random() * (l1 - l0)
        base = colfn(u, v)
        f = lo + rng.random() * (hi - lo)
        col = (base[0] * f, base[1] * f, base[2] * f)
        seg(x, y, x + cos(da) * ln, y + sin(da) * ln, th, th * 0.5, col, a)


# ------------------------------------------------------------------ background
def background():
    gx, gy = 225.0, 255.0
    dx2 = [(x - gx) ** 2 for x in range(W)]
    light = (246, 198, 130)
    dark = (156, 80, 42)
    wl, wr, wt, wb = 45.0, 425.0, 35.0, 470.0
    wx = []
    for x in range(W):
        s = smooth((x - wl) / 38.0) * smooth((wr - x) / 38.0)
        bar = abs(x - 235.0)
        s *= 1.0 - 0.55 * smooth(1.0 - bar / 9.0)
        wx.append(s)
    floor_a = (138, 74, 42)
    floor_b = (108, 54, 30)
    for y in range(H):
        dy2 = (y - gy) ** 2
        s = smooth((y - wt) / 38.0) * smooth((wb - y) / 38.0)
        bar = abs(y - 262.0)
        s *= 1.0 - 0.55 * smooth(1.0 - bar / 9.0)
        fl = smooth((y - 742) / 22.0)
        fcol = mix(floor_a, floor_b, clamp((y - 742) / 282.0))
        base = y * W
        for x in range(W):
            t = sqrt(dx2[x] + dy2) / 1050.0
            t = t ** 0.85
            if t > 1:
                t = 1.0
            r = light[0] + (dark[0] - light[0]) * t
            g = light[1] + (dark[1] - light[1]) * t
            b = light[2] + (dark[2] - light[2]) * t
            w = wx[x] * s
            if w > 0.002:
                w *= 0.96
                r += (255 - r) * w
                g += (240 - g) * w
                b += (192 - b) * w
            if fl > 0:
                fa = fl
                fr = fcol[0] * (1.0 - 0.25 * (x / 1024.0) + 0.15)
                r += (fr - r) * fa
                g += (fcol[1] - g) * fa
                b += (fcol[2] - b) * fa
            i = base + x
            R[i] = r
            G[i] = g
            B[i] = b


def bokeh():
    items = [
        (780, 75, 42, 1.0), (620, 55, 30, 0.8), (533, 70, 20, 0.7), (895, 50, 19, 0.7),
        (802, 113, 44, 1.0), (575, 134, 32, 0.9), (465, 212, 50, 1.0), (510, 215, 62, 0.9),
        (438, 170, 22, 0.8), (525, 166, 18, 0.7), (990, 125, 33, 0.8), (885, 145, 27, 0.8),
        (862, 182, 48, 1.0), (752, 205, 40, 1.0), (790, 225, 48, 0.9), (855, 218, 62, 0.8),
        (660, 295, 66, 1.1), (695, 308, 27, 0.8), (925, 322, 40, 0.9), (990, 345, 56, 0.9),
        (770, 408, 33, 0.9), (973, 443, 18, 0.7), (130, 520, 22, 0.5), (60, 640, 30, 0.4),
    ]
    for (x, y, r, k) in items:
        tint = (255, 226, 160) if (x * 7 + y) % 3 else (255, 190, 140)

        def cf(u, v, px, py, tint=tint, k=k):
            rr = sqrt(u * u + v * v)
            return (tint[0], tint[1], tint[2],
                    (0.10 + 0.36 * smooth((rr - 0.8) / 0.2)) * k)
        ell(x, y, r, r, cf, 0.75)


# ---------------------------------------------------------------------- basket
RIM_C = (512.0, 728.0)
RIM_RX = 400.0
RIM_RY = 98.0


def rope(front):
    steps = 1100
    for k in range(steps):
        t = (k / steps) * 6.2832
        s = sin(t)
        if front and s < 0:
            continue
        if not front and s >= 0:
            continue
        x = RIM_C[0] + RIM_RX * cos(t)
        y = RIM_C[1] + RIM_RY * s
        tw = 0.5 + 0.5 * sin(t * 150.0)
        base = mix((142, 92, 44), (214, 160, 88), tw)
        dot(x, y, 12.0, (92, 56, 26), 1.0)
        dot(x, y - 1.5, 10.0, base, 1.0)
        dot(x, y - 4.0, 5.0, mix(base, (255, 224, 150), 0.45), 0.75)


def interior():
    def cf(u, v, x, y):
        return mix((88, 44, 24), (46, 22, 12), clamp(0.5 + v * 0.5))
    ell(RIM_C[0], RIM_C[1], RIM_RX - 8, RIM_RY - 6, cf)


def weave():
    ytop = 726
    arc = []
    for x in range(W):
        q = 1.0 - ((x - 512.0) / RIM_RX) ** 2
        arc.append(RIM_C[1] + RIM_RY * sqrt(q) if q > 0 else 0.0)
    rng = random.Random(7)
    tint = [rng.random() for _ in range(400)]
    for y in range(ytop, H):
        xl = 128.0 + (y - 728) * 0.283
        xr = 896.0 - (y - 728) * 0.30
        row = (y - 728) // 26
        v = (y - 728) % 26
        off = 32 if row % 2 else 0
        yf = 1.0 - 0.38 * clamp((y - 728) / 300.0)
        base = y * W
        for x in range(int(xl) - 1, int(xr) + 2):
            if x < 0 or x >= W:
                continue
            cov = clamp(min(x + 1 - xl, xr - x))
            if cov <= 0:
                continue
            u = (x + off) % 64
            col = (x + off) // 64
            tn = tint[(row * 7 + col * 13) % 400]
            # rounded brick mask
            bu = min(u - 5, 59 - u)
            bv = min(v - 4, 21 - v)
            if bu >= 0 and bv >= 0:
                m = min(bu, bv * 2.2)
                edge = clamp(m / 3.0)
                top = 1.0 - 0.45 * clamp(bv / 6.0) if v < 12 else 0.78 + 0.0
                shade = 0.92 + 0.28 * (1.0 - v / 22.0) + (tn - 0.5) * 0.28
                c = mix((120, 74, 38), (196, 138, 76), edge)
                r0, g0, b0 = c[0] * shade, c[1] * shade, c[2] * shade
                if v < 8:
                    r0 += 18
                    g0 += 14
                    b0 += 8
            else:
                r0, g0, b0 = 104, 62, 32
            cur = 1.0 - 0.45 * ((x - 512.0) / 400.0) ** 2
            f = yf * cur
            dd = y - arc[x]
            if 0 < dd < 46:
                f *= 1.0 - 0.5 * (1.0 - dd / 46.0)
            i = base + x
            R[i] += (r0 * f - R[i]) * cov
            G[i] += (g0 * f - G[i]) * cov
            B[i] += (b0 * f - B[i]) * cov


# ---------------------------------------------------------------------- kitten
def head_col(u, v):
    r2 = u * u + v * v
    t = clamp(r2 ** 0.8 * 0.95)
    c = mix((247, 178, 86), (206, 112, 40), t)
    hl = clamp(0.5 - 0.5 * (u * 0.5 + v * 0.7))
    return (c[0] + 8 * hl, c[1] + 10 * hl, c[2] + 6 * hl)


def ears(rng):
    left = [(312, 480), (346, 306), (366, 276), (392, 280), (498, 392)]
    right = [(718, 505), (706, 326), (688, 300), (660, 308), (552, 398)]
    inl = [(336, 440), (362, 330), (376, 308), (388, 310), (470, 384), (420, 392)]
    inr = [(700, 440), (690, 346), (680, 322), (668, 326), (590, 384), (632, 392)]
    for outer, inner in ((left, inl), (right, inr)):
        poly(outer, lambda x, y: mix((232, 150, 62), (190, 108, 38), clamp((y - 300) / 200.0)))
        poly(inner, lambda x, y: mix((238, 132, 150), (214, 104, 122), clamp((y - 340) / 120.0)))
        xs = [p[0] for p in outer]
        ys = [p[1] for p in outer]
        ox = sum(xs) / len(xs)
        oy = sum(ys) / len(ys) + 80
        cnt = 0
        while cnt < 520:
            x = min(xs) + rng.random() * (max(xs) - min(xs))
            y = min(ys) + rng.random() * (max(ys) - min(ys))
            if not pip(outer, x, y):
                continue
            cnt += 1
            ang = math.atan2(y - oy, x - ox) + (rng.random() - 0.5) * 0.5
            f = 0.85 + rng.random() * 0.4
            pink = pip(inner, x, y)
            base = (240, 160, 170) if pink else (232, 148, 60)
            ln = 12 + rng.random() * 14
            seg(x, y, x + cos(ang) * ln, y + sin(ang) * ln, 0.8, 0.45,
                (base[0] * f, base[1] * f, base[2] * f), 0.8)


def eye(cx, cy, rx, ry, px, py):
    ell(cx, cy + 3, rx + 9, ry + 9, (74, 36, 14), 0.35, soft=10)
    ell(cx, cy, rx + 6, ry + 6, (34, 18, 8))

    def iris(u, v, x, y):
        r = sqrt(u * u + v * v)
        a = math.atan2(v, u)
        streak = 0.5 + 0.5 * sin(a * 26.0 + r * 3.0)
        c = mix((255, 214, 80), (150, 96, 8), clamp((r - 0.25) / 0.7) ** 1.2)
        k = 0.88 + 0.22 * streak * clamp(r * 1.4)
        if r > 0.9:
            c = mix(c, (60, 34, 6), (r - 0.9) / 0.1)
        top = clamp(-v * 1.6 - 0.1)
        k *= 1.0 - 0.45 * top
        low = clamp((v - 0.35) * 1.8) * clamp(1.2 - r)
        return (c[0] * k + 40 * low, c[1] * k + 36 * low, c[2] * k + 8 * low)
    ell(cx, cy, rx, ry, iris)
    ell(cx + px, cy + py, rx * 0.5, ry * 0.52, (14, 7, 4))
    ell(cx - rx * 0.36, cy - ry * 0.4, 15, 15, (255, 255, 255))
    ell(cx + rx * 0.33, cy + ry * 0.33, 7, 7, (255, 255, 255), 0.9)
    ell(cx + rx * 0.5, cy - ry * 0.45, 4, 4, (255, 255, 255), 0.8)
    # warm bounce glow in the lower iris + soft upper-lid shadow
    ell(cx, cy + ry * 0.62, rx * 0.55, ry * 0.2, (255, 226, 120), 0.35, soft=12)
    ell(cx, cy - ry * 1.02, rx * 1.05, ry * 0.3, (60, 28, 10), 0.35, soft=10)
    # lash line over the top of the eye
    for k in range(40):
        t = 3.4 + k * (2.6 - 0.0) / 39.0 * 0.0 + k * 0.0 + (k / 39.0) * 2.5
        dot(cx + (rx + 5) * cos(t), cy + (ry + 5) * sin(t), 2.4, (30, 16, 8), 0.9)


def kitten():
    rng = random.Random(1234)
    # body
    ell(512, 715, 238, 130, lambda u, v, x, y: head_col(u * 0.9, v * 0.9 - 0.2))
    fur(512, 715, 238, 120, 900, lambda u, v: head_col(u, v), rng, 12, 24, 512, 560)
    ears(rng)
    # head
    hcx, hcy, hrx, hry = 512, 556, 238, 180
    ell(hcx, hcy, hrx, hry, lambda u, v, x, y: head_col(u, v))
    eyes_avoid = [(418, 558, 80, 82), (602, 570, 82, 82)]
    fur(hcx, hcy, hrx, hry, 8500, head_col, rng, 12, 30, 512, 612, eyes_avoid, over=1.04)
    # forehead stripes
    stripe = (120, 62, 22)
    for (x0, y0, x1, y1) in ((455, 392, 447, 455), (524, 384, 528, 448), (588, 394, 596, 456)):
        seg(x0, y0, x1, y1, 11, 4, stripe, 0.22)
        seg(x0, y0, x1, y1, 8, 3, stripe, 0.30)
    for (x0, y0, x1, y1) in ((282, 548, 350, 562), (292, 590, 352, 596),
                             (738, 560, 668, 568), (728, 600, 662, 600)):
        seg(x0, y0, x1, y1, 9, 3, stripe, 0.25)
        seg(x0, y0, x1, y1, 6, 2, stripe, 0.3)
    # muzzle
    ell(512, 655, 120, 68, (254, 236, 210), 0.92, soft=44)
    fur(512, 655, 112, 58, 900, lambda u, v: (252, 236, 212), rng, 8, 16, 512, 620, lo=0.9, hi=1.05)
    # cheeks
    ell(372, 628, 44, 26, (238, 120, 112), 0.35, soft=34)
    ell(655, 636, 44, 26, (238, 120, 112), 0.35, soft=34)
    # eyes
    eye(418, 556, 62, 66, 3, 2)
    eye(602, 570, 64, 66, -3, 2)
    # nose
    poly([(482, 602), (530, 602), (512, 624), (500, 624)], (232, 118, 138))
    ell(506, 607, 24, 6, (252, 170, 184), 0.7)
    ell(500, 606, 8, 3, (255, 225, 232), 0.8)
    mc = (84, 38, 40)
    seg(506, 624, 506, 641, 1.6, 1.6, mc, 0.9)
    curve((506, 641), (498, 658), (478, 656), (471, 646), 1.7, 1.2, mc, 0.9, 30)
    curve((506, 641), (516, 658), (538, 656), (542, 645), 1.7, 1.2, mc, 0.9, 30)
    # whiskers
    for side in (-1, 1):
        sx = 512 + side * 60
        for (ey, cyo) in ((600, -6), (636, 10), (676, 24)):
            ex = 512 + side * 248
            p1 = (512 + side * 130, 640 + cyo)
            p2 = (512 + side * 200, ey + cyo * 0.4)
            curve((sx, 640), p1, p2, (ex, ey), 1.25, 0.7, (255, 252, 244), 0.92, 90)


def paws(rng):
    for (cx, cy, rx, ry) in ((421, 778, 64, 46), (610, 778, 64, 46)):
        ell(cx, cy + 6, rx + 6, ry + 6, (60, 28, 10), 0.4, soft=14)
        pc = lambda u, v, x=0, y=0: head_col(u * 0.8, v * 0.7 + 0.1)
        ell(cx, cy, rx, ry, lambda u, v, x, y: pc(u, v))
        fur(cx, cy, rx, ry, 420, pc, rng, 9, 18, cx, cy - 60, over=1.0, lo=0.85, hi=1.2)
        for k in (-1, 0, 1):
            seg(cx + k * 24, cy + 6, cx + k * 28, cy + 40, 2.2, 1.2, (150, 80, 30), 0.85)
        ell(cx, cy, rx, ry, (255, 220, 160), 0.0)


# ----------------------------------------------------------------------- yarn
def yarn(cx, cy, r, base, hi, dk, nstr, seed, thick):
    rng = random.Random(seed)
    L = (-0.5, -0.6, 0.62)

    def shade(u, v):
        q = u * u + v * v
        nz = sqrt(clamp(1 - q))
        d = clamp(u * L[0] + v * L[1] + nz * L[2])
        return d

    def cf(u, v, x, y):
        d = shade(u, v)
        c = mix(dk, base, clamp(d * 1.25))
        c = mix(c, hi, clamp((d - 0.7) * 2.2))
        return c
    ell(cx, cy, r, r, cf)
    for _ in range(nstr):
        a = rng.random() * 6.2832
        rr = sqrt(rng.random()) * 0.95
        u, v = cos(a) * rr, sin(a) * rr
        ang = 0.5 + (rng.random() - 0.5) * 1.6
        curv = (rng.random() - 0.5) * 0.12
        light = rng.random() < 0.5
        for _s in range(34):
            if u * u + v * v > 0.93:
                break
            d = shade(u, v)
            c = mix(dk, hi if light else base, clamp(d * 1.1))
            f = 0.85 if not light else 1.1
            dot(cx + u * r, cy + v * r, thick, (c[0] * f, c[1] * f, c[2] * f), 0.75)
            u += cos(ang) * 0.028
            v += sin(ang) * 0.028
            ang += curv


def yarns():
    ell(842, 992, 118, 22, (30, 10, 4), 0.55, soft=26)
    ell(150, 985, 62, 13, (30, 10, 4), 0.5, soft=20)
    yarn(150, 930, 52, (226, 206, 168), (250, 238, 214), (140, 116, 84), 90, 21, 1.0)
    yarn(845, 890, 100, (202, 70, 86), (246, 170, 176), (112, 22, 40), 330, 5, 1.4)
    p0, p1, p2, p3 = (689, 812), (700, 900), (728, 980), (792, 954)
    curve((p0[0] + 3, p0[1] + 4), (p1[0] + 3, p1[1] + 4), (p2[0] + 3, p2[1] + 4),
          (p3[0] + 3, p3[1] + 4), 3.0, 3.0, (60, 20, 14), 0.3, 80)
    curve(p0, p1, p2, p3, 2.8, 2.8, (200, 52, 78), 1.0, 90)
    curve((p0[0] - 0.8, p0[1]), (p1[0] - 0.8, p1[1]), (p2[0] - 0.8, p2[1]),
          (p3[0] - 0.8, p3[1]), 1.0, 1.0, (244, 130, 148), 0.8, 90)


# ------------------------------------------------------------------------ PNG
def encode():
    vx = [((x - 511.5) / 512.0) ** 2 for x in range(W)]
    raw = bytearray()
    prev = bytes(W * 3)
    for y in range(H):
        vy = ((y - 511.5) / 512.0) ** 2
        base = y * W
        row = bytearray(W * 3)
        for x in range(W):
            v = 1.0 - 0.13 * (vx[x] + vy)
            i = base + x
            r = R[i] * v
            g = G[i] * v
            b = B[i] * v
            j = x * 3
            row[j] = 0 if r < 0 else 255 if r > 255 else int(r + 0.5)
            row[j + 1] = 0 if g < 0 else 255 if g > 255 else int(g + 0.5)
            row[j + 2] = 0 if b < 0 else 255 if b > 255 else int(b + 0.5)
        raw.append(2)
        raw.extend(bytes((a - b) & 255 for a, b in zip(row, prev)))
        prev = bytes(row)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    background()
    bokeh()
    interior()
    rope(False)
    kitten()
    weave()
    rope(True)
    paws(random.Random(99))
    yarns()
    data = encode()
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "entry.png"), "wb") as f:
            f.write(data)
    except OSError as e:
        print("warning: could not write", out, e, file=sys.stderr)
    try:
        loc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        os.makedirs(loc, exist_ok=True)
        with open(os.path.join(loc, "entry.png"), "wb") as f:
            f.write(data)
    except OSError:
        pass


if __name__ == "__main__":
    main()

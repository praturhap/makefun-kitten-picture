"""Cutest Kitten Picture Showdown entry.

A ginger tabby kitten peeking out of a woven basket, yarn balls, warm window
light and bokeh -- drawn entirely in code with ZERO third-party dependencies:
a tiny scanline rasterizer + blur + PNG encoder written from scratch on top of
the Python standard library (zlib/struct only). Deterministic: same bytes on
every run.
"""
import math
import os
import random
import struct
import sys
import zlib
from itertools import accumulate

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # the repo's own modules (python3 -P -s drops cwd)

W = 1024
RP, GP, BP = bytearray(W * W), bytearray(W * W), bytearray(W * W)
PL = (RP, GP, BP)
TAU = math.tau


# ----------------------------------------------------------------- colours
def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def shade(c, f):
    """f>0 lighter/warmer, f<0 darker/browner."""
    if f >= 0:
        return lerp(c, (255, 240, 215), min(1, f))
    return lerp(c, (55, 28, 14), min(1, -f))


def clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


# ----------------------------------------------------------------- blending
def blend(y, x0, al, col):
    """Blend one solid colour over row y starting at x0; al = ints 0..255."""
    base = y * W + x0
    end = base + len(al)
    for pl, c in zip(PL, col):
        seg = pl[base:end]
        pl[base:end] = bytes([o + ((c - o) * a) // 255 for o, a in zip(seg, al)])


def blend_px(y, x0, al, cols):
    """Blend per-pixel colours (three lists) over a row."""
    base = y * W + x0
    end = base + len(al)
    for pl, cl in zip(PL, cols):
        seg = pl[base:end]
        pl[base:end] = bytes([o + ((c - o) * a) // 255 for o, c, a in zip(seg, cl, al)])


# --------------------------------------------------------------- rasterizer
def raster(prims, ss=4, lim=W):
    """Scanline AA rasterizer. Returns {y: (x0, bytearray coverage 0..255)}."""
    sub = {}
    top = lim * ss
    for p in prims:
        if p[0] == "e":
            _, cx, cy, rx, ry, half = p
            if rx <= 0 or ry <= 0:
                continue
            ya = cy if half else cy - ry
            j0 = max(0, math.ceil(ya * ss - 0.5))
            j1 = min(top - 1, math.floor((cy + ry) * ss - 0.5))
            for j in range(j0, j1 + 1):
                dy = ((j + 0.5) / ss - cy) / ry
                t = 1 - dy * dy
                if t > 0:
                    w = rx * math.sqrt(t)
                    sub.setdefault(j, []).append((cx - w, cx + w))
        else:
            pts = p[1]
            n = len(pts)
            cr = {}
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if y0 == y1:
                    continue
                if y0 > y1:
                    x0, y0, x1, y1 = x1, y1, x0, y0
                j0 = max(0, math.ceil(y0 * ss - 0.5))
                j1 = min(top - 1, math.ceil(y1 * ss - 0.5) - 1)
                sl = (x1 - x0) / (y1 - y0)
                for j in range(j0, j1 + 1):
                    cr.setdefault(j, []).append(x0 + ((j + 0.5) / ss - y0) * sl)
            for j, xs in cr.items():
                xs.sort()
                lst = sub.setdefault(j, [])
                for k in range(0, len(xs) - 1, 2):
                    lst.append((xs[k], xs[k + 1]))
    rows = {}
    for y in sorted({j // ss for j in sub}):
        ivs = []
        for j in range(y * ss, y * ss + ss):
            iv = sub.get(j)
            if not iv:
                continue
            iv.sort()
            a, b = iv[0]
            for c, d in iv[1:]:
                if c <= b:
                    if d > b:
                        b = d
                else:
                    ivs.append((a, b))
                    a, b = c, d
            ivs.append((a, b))
        ivs = [(max(a, 0.0), min(b, float(lim))) for a, b in ivs]
        ivs = [(a, b) for a, b in ivs if b > a]
        if not ivs:
            continue
        xs = int(min(a for a, b in ivs))
        xe = int(math.ceil(max(b for a, b in ivs)))
        n = xe - xs + 1
        part = [0.0] * (n + 1)
        dif = [0.0] * (n + 2)
        for a, b in ivs:
            a -= xs
            b -= xs
            ia, ib = int(a), int(b)
            if ia == ib:
                part[ia] += b - a
            else:
                part[ia] += ia + 1 - a
                part[ib] += b - ib
                dif[ia + 1] += 1
                dif[ib] -= 1
        n = min(n, lim - xs)
        out = bytearray(n)
        run = 0.0
        k = 255.0 / ss
        for i in range(n):
            run += dif[i]
            v = (run + part[i]) * k
            out[i] = 255 if v >= 254.5 else int(v + 0.5)
        rows[y] = (xs, out)
    return rows


class Shape:
    """A union of ellipses / polygons / thick lines."""

    def __init__(self):
        self.p = []
        self._m = None
        self._d = None

    def e(self, cx, cy, rx, ry, half=0):
        self.p.append(("e", cx, cy, rx, ry, half))
        return self

    def poly(self, pts):
        self.p.append(("p", list(pts)))
        return self

    def line(self, pts, w, caps=True):
        h = w / 2.0
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            dx, dy = x1 - x0, y1 - y0
            l = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / l * h, dx / l * h
            self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
        if caps:
            for x, y in pts:
                self.e(x, y, h, h)
        return self

    def rpoly(self, pts, r):
        self.poly(pts)
        n = len(pts)
        for i, (x, y) in enumerate(pts):
            self.e(x, y, r, r)
            self.line([pts[i], pts[(i + 1) % n]], 2 * r, caps=False)
        return self

    def mask(self):
        if self._m is None:
            self._m = raster(self.p)
        return self._m

    def dense(self):
        if self._d is None:
            d = bytearray(W * W)
            for y, (x0, row) in self.mask().items():
                d[y * W + x0:y * W + x0 + len(row)] = row
            self._d = d
        return self._d

    def bb(self):
        m = self.mask()
        return (min(v[0] for v in m.values()), min(m), max(v[0] + len(v[1]) for v in m.values()), max(m) + 1)


def fill(sh, col, alpha=255, clip=None):
    for y, (x0, row) in sh.mask().items():
        n = len(row)
        if clip is not None:
            c = clip[y * W + x0:y * W + x0 + n]
            blend(y, x0, [a * cc * alpha // 65025 for a, cc in zip(row, c)], col)
        elif alpha != 255:
            blend(y, x0, [a * alpha // 255 for a in row], col)
        else:
            i0 = row.find(255)
            i1 = row.rfind(255)
            if i0 >= 0 and i1 - i0 > 8 and row.count(255) == i1 - i0 + 1:
                if i0:
                    blend(y, x0, row[:i0], col)
                b = y * W + x0 + i0
                for pl, c in zip(PL, col):
                    pl[b:b + i1 - i0 + 1] = bytes([c]) * (i1 - i0 + 1)
                if i1 < n - 1:
                    blend(y, x0 + i1 + 1, row[i1 + 1:], col)
            else:
                blend(y, x0, row, col)


def box1(a, r):
    n = len(a)
    P = [0.0] + list(accumulate(a))
    d = 2 * r + 1
    return [(P[min(n, i + r + 1)] - P[max(0, i - r)]) / d for i in range(n)]


class Soft:
    """Blurred (low-res, bilinearly upsampled) version of a shape."""

    def __init__(self, sh, sigma, dx=0.0, dy=0.0):
        k = 4 if sigma >= 10 else 2 if sigma >= 4 else 1
        self.k = k
        prims = []
        for p in sh.p:
            if p[0] == "e":
                prims.append(("e", (p[1] + dx) / k, (p[2] + dy) / k, p[3] / k, p[4] / k, p[5]))
            else:
                prims.append(("p", [((x + dx) / k, (y + dy) / k) for x, y in p[1]]))
        m = raster(prims, 2 if k > 1 else 4, W // k)
        self.empty = not m
        if self.empty:
            return
        sl = sigma / k
        r = max(1, int(round((math.sqrt(4 * sl * sl + 1) - 1) / 2))) if sl >= 0.6 else 0
        pad = 3 * r + 2
        ys, ye = min(m), max(m)
        xs = min(v[0] for v in m.values())
        xe = max(v[0] + len(v[1]) for v in m.values())
        self.gx0, self.gy0 = xs - pad, ys - pad
        gw, gh = xe - xs + 2 * pad, ye - ys + 1 + 2 * pad
        self.gw, self.gh = gw, gh
        grid = [[0.0] * gw for _ in range(gh)]
        for y, (x0, row) in m.items():
            o = x0 - self.gx0
            grid[y - self.gy0][o:o + len(row)] = [v / 255.0 for v in row]
        if r:
            for _ in range(3):
                grid = [box1(row, r) for row in grid]
                grid = [list(c) for c in zip(*[box1(c, r) for c in zip(*grid)])]
        self.rows = [[0.0] + row + [0.0, 0.0] for row in grid]
        self.zero = [0.0] * (gw + 3)
        self.tab = {}
        self.bb = (self.gx0 * k, self.gy0 * k, (self.gx0 + gw) * k, (self.gy0 + gh) * k)

    def rowvals(self, y, x0, x1):
        k = self.k
        fy = (y + 0.5) / k - 0.5 - self.gy0
        j = math.floor(fy)
        t = fy - j
        if j < -1 or j >= self.gh:
            return None
        r0 = self.rows[j] if j >= 0 else self.zero
        r1 = self.rows[j + 1] if 0 <= j + 1 < self.gh else self.zero
        m = [a + (b - a) * t for a, b in zip(r0, r1)]
        key = (x0, x1)
        tb = self.tab.get(key)
        if tb is None:
            I, F = [], []
            for x in range(x0, x1):
                fx = (x + 0.5) / k - 0.5 - self.gx0
                i = math.floor(fx)
                f = fx - i
                if i < -1:
                    i, f = -1, 0.0
                elif i > self.gw:
                    i, f = self.gw, 0.0
                I.append(i + 1)
                F.append(f)
            tb = self.tab[key] = (I, F)
        return [m[i] + (m[i + 1] - m[i]) * f for i, f in zip(*tb)]

    def paint(self, col, alpha=1.0, mode="mul", dense=None, bb=None):
        if self.empty:
            return
        xa, ya, xb, yb = bb or self.bb
        xa, ya, xb, yb = max(xa, 0), max(ya, 0), min(xb, W), min(yb, W)
        if xb <= xa:
            return
        K = alpha * 255.0
        for y in range(ya, yb):
            v = self.rowvals(y, xa, xb)
            if v is None:
                continue
            if dense is None:
                al = [int(t * K) for t in v]
            else:
                c = dense[y * W + xa:y * W + xb]
                if mode == "mul":
                    al = [int(t * alpha * cc) for t, cc in zip(v, c)]
                elif mode == "edge":
                    al = [int((1 - t) * alpha * cc) for t, cc in zip(v, c)]
                else:  # rim
                    al = [int(min(255.0, max(0.0, cc - t * 255.0) * 1.6) * alpha) for t, cc in zip(v, c)]
            blend(y, xa, al, col)


def shadow(sh, sigma, dx, dy, alpha, col=(60, 25, 10)):
    Soft(sh, sigma, dx, dy).paint(col, alpha)


def edge_shade(sh, col, strength, radius):
    Soft(sh, radius).paint(col, strength, "edge", sh.dense(), sh.bb())


def rim_light(sh, col, dx, dy, strength, blur):
    Soft(sh, blur, dx, dy).paint(col, strength, "rim", sh.dense(), sh.bb())


# ------------------------------------------------------------- strokes/fur
_OFFS = {}


def offs(w):
    if w not in _OFFS:
        if w % 2 == 0:
            _OFFS[w] = [(i, j) for i in range(-w // 2, w // 2) for j in range(-w // 2, w // 2)
                        if math.hypot(i + 0.5, j + 0.5) <= w / 2 + 0.1]
        else:
            h = w // 2
            _OFFS[w] = [(i, j) for i in range(-h, h + 1) for j in range(-h, h + 1) if math.hypot(i, j) <= w / 2 + 0.2]
    return _OFFS[w]


def stroke(pts, col, w, clip=None, alpha=255):
    o = offs(w)
    even = w % 2 == 0
    step = max(0.8, w * 0.45)
    cr, cg, cb = col
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        dx, dy = xb - xa, yb - ya
        st = max(1, int(math.hypot(dx, dy) / step) + 1)
        for i in range(st + 1):
            x = xa + dx * i / st
            y = ya + dy * i / st
            if even:
                bx, by = int(math.floor(x + 0.5)), int(math.floor(y + 0.5))
            else:
                bx, by = int(math.floor(x)), int(math.floor(y))
            for ox, oy in o:
                px, py = bx + ox, by + oy
                if 0 <= px < W and 0 <= py < W:
                    q = py * W + px
                    a = 255 if clip is None else clip[q]
                    if a == 0:
                        continue
                    if alpha != 255:
                        a = a * alpha // 255
                    if a == 255:
                        RP[q], GP[q], BP[q] = cr, cg, cb
                    else:
                        RP[q] += ((cr - RP[q]) * a) // 255
                        GP[q] += ((cg - GP[q]) * a) // 255
                        BP[q] += ((cb - BP[q]) * a) // 255


def fur(clip, bbox, base, n, L, angfn, rng, w=2, light=0.22, dark=0.2, X=None):
    x0, y0, x1, y1 = bbox
    for _ in range(n):
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        gx, gy = X(x, y) if X else (x, y)
        ix, iy = int(gx), int(gy)
        if not (0 <= ix < W and 0 <= iy < W) or clip[iy * W + ix] < 128:
            continue
        a = angfn(x, y) + rng.gauss(0, 0.28)
        l = L * rng.uniform(0.55, 1.35)
        col = shade(base, rng.uniform(-dark, light))
        mx, my = x + math.cos(a) * l * 0.5, y + math.sin(a) * l * 0.5
        a2 = a + rng.uniform(-0.35, 0.35)
        ex, ey = mx + math.cos(a2) * l * 0.5, my + math.sin(a2) * l * 0.5
        pts = [(x, y), (mx, my), (ex, ey)]
        if X:
            pts = [X(px, py) for px, py in pts]
        stroke(pts, col, w, clip)


def hair_path(pts, color, width, rng, hairs, jitter, clip):
    fill(Shape().line(pts, width), color, 255, clip)
    for _ in range(hairs):
        i = rng.randrange(len(pts) - 1)
        t = rng.random()
        x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t + rng.gauss(0, width * 0.45)
        y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t + rng.gauss(0, width * 0.45)
        a = rng.uniform(0, TAU)
        l = jitter * rng.uniform(0.6, 1.4)
        stroke([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], shade(color, rng.uniform(-0.1, 0.15)), 2, clip)


def mkT(cx, cy, deg, dx=0.0, dy=0.0):
    """Counter-clockwise (visual) rotation about (cx, cy), then shift."""
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)

    def T(x, y):
        a, b = x - cx, y - cy
        return (cx + a * c + b * s + dx, cy - a * s + b * c + dy)
    return T


def rect(x0, y0, x1, y1, col, clip):
    for y in range(max(0, y0), min(W, y1)):
        xa, xb = max(0, x0), min(W, x1)
        if xb > xa:
            blend(y, xa, clip[y * W + xa:y * W + xb], col)


def rrect(x0, y0, x1, y1, r, col, clip):
    for y in range(max(0, y0), min(W, y1 + 1)):
        d = min(y - y0, y1 - y)
        ins = 0
        if d < r:
            ins = int(round(r - math.sqrt(max(0.0, r * r - (r - d - 0.5) ** 2))))
        xa, xb = max(0, x0 + ins), min(W, x1 + 1 - ins)
        if xb > xa:
            blend(y, xa, clip[y * W + xa:y * W + xb], col)


# ------------------------------------------------------------------- eyes
def mix(c, d, k):
    return [c[0] + (d[0] - c[0]) * k, c[1] + (d[1] - c[1]) * k, c[2] + (d[2] - c[2]) * k]


def eye(cx, cy, r, dk, lt, look, tilt):
    """Big glossy kitten eye, shaded per pixel."""
    th = math.radians(tilt)
    ct, st = math.cos(th), math.sin(th)
    half = int(r * 1.35) + 2
    ix, iy = int(cx), int(cy)
    liner = (38, 20, 14)
    lx, ly = look[0] * 0.18, look[1] * 0.18
    hl = ((-0.33, -0.36, 0.27, (255, 255, 255), 1.0), (0.34, 0.38, 0.12, (255, 252, 240), 0.92),
          (0.12, -0.55, 0.06, (255, 255, 255), 0.86))
    for y in range(iy - half, iy + half):
        if not 0 <= y < W:
            continue
        rs, gs, bs, als = [], [], [], []
        for x in range(ix - half, ix + half):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            u = (dx * ct - dy * st) / r
            v = (dx * st + dy * ct) / r
            e = math.hypot(u, v / 1.07)
            if e > 1.12:
                rs.append(0), gs.append(0), bs.append(0), als.append(0)
                continue
            A = clamp01((1.07 - e) * r + 0.5)
            c = list(liner)
            ae = clamp01((1 - e) * r + 0.5)
            if ae > 0:
                t0 = clamp01((1 - e) / 0.6)
                e2 = math.hypot(u, (v - 0.16 * t0) / 1.02)
                t = clamp01((1 - e2) / 0.6) ** 0.85
                ic = mix(dk, lt, t)
                # radial iris fibres: subtle streaks that make the eyes look alive
                fa = math.atan2(v, u)
                fib = 0.5 + 0.5 * math.sin(fa * 23 + 3 * math.sin(fa * 5))
                ic = mix(ic, (255, 225, 110) if fib > 0.5 else (110, 60, 10), 0.16 * abs(fib - 0.5) * 2 * clamp01((e - 0.2) / 0.3) * clamp01((0.95 - e) / 0.2))
                pa = clamp01((1 - math.hypot((u - lx) / 0.5, (v - ly) / 0.52)) * 0.5 * r + 0.5)
                ic = mix(ic, (18, 10, 8), pa)
                ic = mix(ic, (30, 14, 8), 0.7 * clamp01((e - 0.7) / 0.3) ** 1.5)
                ic = mix(ic, (20, 8, 6), 0.8 * clamp01((math.hypot(u, (v - 0.34) / 1.07) - 1) * r / 7 + 0.5))
                ic = mix(ic, lt, 0.5 * clamp01((math.hypot(u, (v + 0.22) / 1.07) - 1) * r / 9 + 0.5))
                c = mix(c, ic, ae)
            for hx, hy, hr, hc, ha in hl:
                a = clamp01((hr - math.hypot(u - hx, v - hy)) * r + 0.5) * ha
                if a > 0:
                    c = mix(c, hc, a)
            if 0.94 < e < 1.09:
                ang = math.degrees(math.atan2(v, u)) % 360
                if 195 <= ang <= 345:
                    la = clamp01((1.08 - e) * r + 0.5) * clamp01((e - 0.95) * r + 0.5)
                    c = mix(c, (30, 15, 10), la)
                    A = max(A, la)
            rs.append(int(c[0])), gs.append(int(c[1])), bs.append(int(c[2])), als.append(int(A * 255))
        blend_px(y, ix - half, als, (rs, gs, bs))


# ------------------------------------------------------------------ scene
PAL = dict(base=(232, 150, 70), stripe=(150, 78, 32), muzzle=(255, 232, 200), ear=(238, 150, 150),
           inner_fur=(255, 225, 190), nose=(236, 128, 140), iris_dark=(150, 90, 20), iris_light=(240, 200, 70))
BASE = PAL["base"]


def background(rng):
    c0, c1 = (255, 214, 150), (176, 92, 52)
    tabs = [[], [], []]
    for d in range(1300):
        c = lerp(c0, c1, min(1.0, d / 727.0))
        for i in range(3):
            tabs[i].append(c[i])
    dx2 = [(x - 400) ** 2 for x in range(W)]
    for y in range(W):
        dy2 = (y - 330) ** 2
        idx = [int((a + dy2) ** 0.5) for a in dx2]
        for pl, tb in zip(PL, tabs):
            pl[y * W:(y + 1) * W] = bytes([tb[i] for i in idx])
    # soft window
    Soft(Shape().poly([(40, 40), (400, 40), (400, 470), (40, 470)]), 30).paint((255, 244, 205), 1.0)
    pane = Shape().poly([(205, 40), (219, 40), (219, 471), (205, 471)]).poly([(40, 250), (401, 250), (401, 263), (40, 263)])
    Soft(pane, 6).paint((255, 190, 120), 120 / 255.0)
    # light shafts
    Soft(Shape().poly([(120, 120), (420, 40), (1000, 760), (700, 900)]), 26).paint((255, 236, 180), 70 / 255.0)
    Soft(Shape().poly([(300, 200), (520, 120), (1024, 560), (900, 700)]), 26).paint((255, 236, 180), 50 / 255.0)
    # bokeh
    cols = [(255, 230, 160), (255, 190, 120), (255, 245, 210), (255, 160, 100)]
    for _ in range(26):
        x, y = rng.uniform(380, 1000), rng.uniform(20, 520)
        r = rng.uniform(18, 70)
        c = rng.choice(cols)
        a = rng.randint(35, 110)
        ring = shade(c, 0.4)
        xa, xb = max(0, int(x - r - 2)), min(W, int(x + r + 3))
        for yy in range(max(0, int(y - r - 2)), min(W, int(y + r + 3))):
            dy2 = (yy + 0.5 - y) ** 2
            ds = [math.sqrt((xx + 0.5 - x) ** 2 + dy2) for xx in range(xa, xb)]
            cov = [clamp01(r + 0.5 - d) for d in ds]
            blend(yy, xa, [int(q * a) for q in cov], c)
            blend(yy, xa, [int(q * clamp01(d - (r - 2) + 0.5) * min(255, a + 50)) for q, d in zip(cov, ds)], ring)
    # floor
    ye = [760 - 20 * x / 1024.0 for x in range(W)]
    g0, g1 = (208, 130, 80), (140, 70, 40)
    for y in range(725, W):
        col = lerp(g0, g1, y / 1024.0)
        blend(y, 0, [int(255 * clamp01((y + 0.5 - e) / 16.0 + 0.5)) for e in ye], col)


def head(rng):
    R = 205
    ox = oy = 512
    T = mkT(512, 512, -5, 0, 33)

    def P(x, y):
        return T(ox + x * R, oy + y * R)

    def PL_(pts):
        return [P(*p) for p in pts]

    # ---- shapes
    ears = []
    for s in (-1, 1):
        ears.append((s, Shape().rpoly(PL_([(s * 0.90, -0.30), (s * 0.76, -1.06), (s * 0.30, -0.72)]), 0.10 * R),
                     Shape().rpoly(PL_([(s * 0.88, -0.36), (s * 0.77, -0.84), (s * 0.42, -0.66)]), 0.08 * R)))
    hs = Shape().e(*P(0, 0.06), R, 0.88 * R).e(*P(-0.66, 0.38), 0.47 * R, 0.40 * R).e(*P(0.66, 0.38), 0.47 * R, 0.40 * R)
    sil = Shape()
    sil.p = hs.p + [p for _, em, _ in ears for p in em.p]
    shadow(sil, 20, 8, 18, 0.42)
    # ---- ears
    for s, em, im in ears:
        fill(em, BASE)
        fur(em.dense(), (ox - R * 1.1, oy - R * 1.2, ox + R * 1.1, oy - R * 0.2), BASE, 700, 0.12 * R,
            lambda x, y, s=s: math.atan2(-(y - (oy - 0.2 * R)), x - (ox + s * 0.5 * R)), rng, 2, X=T)
        fill(im, PAL["ear"])
        edge_shade(im, shade(PAL["ear"], -0.35), 0.55, 0.06 * R)
        fur(im.dense(), (ox - R, oy - R, ox + R, oy), PAL["inner_fur"], 260, 0.12 * R,
            lambda x, y, s=s: math.atan2(-(y - (oy - 0.4 * R)), x - (ox + s * 0.62 * R)), rng, 1, 0.2, 0.1, X=T)
        edge_shade(em, shade(BASE, -0.55), 0.5, 0.1 * R)
    # ---- head
    fill(hs, BASE)
    hd = hs.dense()
    bb = (ox - R * 1.15, oy - R * 0.9, ox + R * 1.15, oy + R * 0.9)
    ang = lambda x, y: math.atan2(y - (oy + 0.28 * R), x - ox)
    fur(hd, bb, BASE, 4200, 0.17 * R, ang, rng, 2, 0.25, 0.22, X=T)
    fur(hd, bb, BASE, 2200, 0.11 * R, ang, rng, 1, 0.3, 0.3, X=T)
    for k, (x0, x1) in enumerate([(0.0, 0.0), (-0.28, -0.34), (0.28, 0.34)]):
        pts = PL_([(x0, -0.90), (x0 + (x1 - x0) * 0.4, -0.68), (x1, -0.46 if k else -0.50)])
        hair_path(pts, PAL["stripe"], int(0.075 * R), rng, 70, 0.07 * R, hd)
    for s in (-1, 1):
        for yy in (0.05, 0.22, 0.38):
            pts = PL_([(s * 1.02, yy), (s * 0.86, yy + 0.02), (s * 0.74, yy)])
            hair_path(pts, PAL["stripe"], int(0.06 * R), rng, 40, 0.06 * R, hd)
    # muzzle
    mz = Shape().e(*P(-0.19, 0.46), 0.27 * R, 0.2 * R).e(*P(0.19, 0.46), 0.27 * R, 0.2 * R).e(*P(0, 0.68), 0.22 * R, 0.14 * R)
    Soft(mz, 0.04 * R).paint(PAL["muzzle"], 1.0, "mul", hd)
    fur(mz.dense(), bb, PAL["muzzle"], 1400, 0.1 * R, lambda x, y: math.atan2(y - (oy + 0.38 * R), x - ox), rng, 1, 0.15, 0.12, X=T)
    # blush
    bl = Shape().e(*P(-0.66, 0.40), 0.2 * R, 0.11 * R).e(*P(0.66, 0.40), 0.2 * R, 0.11 * R)
    Soft(bl, 0.07 * R).paint((255, 140, 140), 150 / 255.0, "mul", hd)
    edge_shade(hs, shade(BASE, -0.5), 0.55, 0.16 * R)
    rim_light(hs, (255, 226, 170), 14, 16, 0.5, 9)
    # fuzz poking out past the silhouette
    cxh, cyh = P(0, 0.1)
    xs = [P(-1.2, -0.9)[0], P(1.2, 0.9)[0]]
    for _ in range(2600):
        x = rng.uniform(cxh - 1.2 * R, cxh + 1.2 * R)
        y = rng.uniform(cyh - 1.0 * R, cyh + 1.0 * R)
        ix, iy = int(x), int(y)
        if not (6 <= ix < W - 6 and 6 <= iy < W - 6):
            continue
        q = iy * W + ix
        v = (hd[q] + hd[q - 5] + hd[q + 5] + hd[q - 5 * W] + hd[q + 5 * W]) / 5.0
        if not 40 < v < 215:
            continue
        a = math.atan2(y - cyh, x - cxh) + rng.gauss(0, 0.45)
        l = 0.1 * R * rng.uniform(0.5, 1.3)
        stroke([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], shade(BASE, rng.uniform(-0.2, 0.3)), 2, None, 235)
    # ---- eyes
    for s in (-1, 1):
        ex, ey = P(s * 0.45, 0.1)
        eye(ex, ey, 0.29 * R, PAL["iris_dark"], PAL["iris_light"], (0.5, -0.1), -5 + s * -6)
    # ---- nose + mouth
    nose = Shape().rpoly(PL_([(-0.1, 0.30), (0.1, 0.30), (0, 0.41)]), 0.028 * R)
    fill(nose, PAL["nose"])
    edge_shade(nose, shade(PAL["nose"], -0.35), 0.5, 0.02 * R)
    nx, ny = P(-0.03, 0.315)
    fill(Shape().e(nx + 0.0025 * R, ny + 0.004 * R, 0.0275 * R, 0.016 * R), (255, 235, 235), 200)
    lw = max(3, int(0.016 * R))
    mouth = Shape().line(PL_([(0, 0.41), (0, 0.50)]), lw)
    for s in (-1, 1):
        pts = []
        for i in range(13):
            t = i / 12.0
            pts.append(P(s * 0.15 * t, 0.495 + 0.075 * math.sin(t * math.pi * 0.8) - 0.03 * t * t))
        mouth.line(pts, lw)
    fill(mouth, (95, 48, 40))
    # ---- whiskers
    wh = Shape()
    for s in (-1, 1):
        for ye, bend in ((0.30, -0.10), (0.46, 0.0), (0.62, 0.12)):
            pts = []
            for i in range(14):
                t = i / 13.0
                pts.append(P(s * (0.32 + 0.82 * t), 0.48 + (ye - 0.48) * t * 1.2 + bend * math.sin(t * math.pi * 0.9) * 0.5 + 0.08 * t * t))
            wh.line(pts, 2)
    fill(wh, (255, 247, 232), 215)


def paw(cx, cy, rx, ry, ang, rng):
    T = mkT(cx, cy, ang)
    sh = Shape().e(cx, cy, rx, ry)
    x2, y2 = T(cx - rx * 0.1, cy + ry * 0.35)
    sh.e(x2, y2, rx * 0.95, ry * 0.7)
    shadow(sh, 10, 4, 10, 0.4)
    fill(sh, BASE)
    fur(sh.dense(), (cx - rx, cy - ry, cx + rx, cy + ry * 1.2), BASE, 650, 0.28 * rx,
        lambda x, y: math.pi / 2 + 0.2 * (x - cx) / rx, rng, 2, X=T)
    for k in (-1, 0, 1):
        x = cx + k * rx * 0.42
        stroke([T(x, cy + ry * 0.2), T(x, cy + ry * 0.95)], shade(BASE, -0.45), 3, None, 230)
    edge_shade(sh, shade(BASE, -0.5), 0.55, 0.3 * ry)
    rim_light(sh, (255, 226, 170), 8, 9, 0.45, 5)


def yarn(cx, cy, r, col, rng, nstr, thread_to=None):
    ball = Shape().e(cx, cy, r, r)
    shadow(Shape().e(cx + r * 0.1, cy + r * 0.92, r, r * 0.22), 10, 0, 0, 0.55, (55, 22, 10))
    fill(ball, col)
    d = ball.dense()
    for _ in range(nstr):
        a = rng.uniform(0, math.pi)
        off = rng.uniform(-r, r)
        k = rng.uniform(0.25, 0.9)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(24):
            t = -1 + 2 * i / 23.0
            x = t * r * 1.1
            y = off * math.sqrt(max(0.0, 1 - t * t * 0.25)) + 0.18 * r * math.sin(t * math.pi * (1 + k)) * k
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        stroke(pts, shade(col, rng.uniform(-0.28, 0.3)), rng.choice((3, 4, 5)), d)
    edge_shade(ball, shade(col, -0.65), 0.9, r * 0.5)
    rim_light(ball, (255, 215, 190), r * 0.2, r * 0.22, 0.7, r * 0.1)
    hl = Shape().e(cx - r * 0.325, cy - r * 0.425, r * 0.225, r * 0.175)
    Soft(hl, r * 0.12).paint((255, 235, 220), 120 / 255.0, "mul", d)
    if thread_to:
        x0, y0 = cx - r * 0.7, cy + r * 0.6
        x1, y1 = thread_to
        pts = [(x0 + (x1 - x0) * i / 39.0, y0 + (y1 - y0) * i / 39.0 + math.sin(i / 39.0 * math.pi) * 60) for i in range(40)]
        fill(Shape().line([(x + 3, y + 5) for x, y in pts], 6), (90, 40, 25))
        fill(Shape().line(pts, 6), col)
        fill(Shape().line([(x - 1, y - 1) for x, y in pts], 2), shade(col, 0.3))


def basket(rng):
    cx, ytop, rx, ry, ybot, bx, by = 512, 720, 385, 92, 960, 310, 70
    wall = Shape().poly([(cx - rx, ytop), (cx + rx, ytop), (cx + bx, ybot), (cx - bx, ybot)]).e(cx, ybot, bx, by).e(cx, ytop, rx, ry, 1)
    shadow(Shape().e(cx, ybot + 20, bx + 60, by + 25), 26, 0, 8, 170 / 255.0)
    fill(Shape().e(cx, ytop, rx + 18, ry + 16), (150, 92, 48))
    fill(Shape().e(cx, ytop, rx, ry), (70, 34, 20))
    # kitten body
    body = Shape().e(512, 700, 235, 190)
    fill(body, BASE)
    bd = body.dense()
    fur(bd, (260, 520, 770, 900), BASE, 3500, 30, lambda x, y: math.atan2(y - 600, x - 512), rng, 2)
    edge_shade(body, (110, 50, 20), 0.7, 40)
    for dx in (-130, 0, 130):
        hair_path([(512 + dx, 560), (512 + dx * 1.15, 600), (512 + dx * 1.2, 650)], PAL["stripe"], 16, rng, 40, 12, bd)
    head(rng)
    # front wall: woven texture + cylinder shading
    bc = (196, 130, 68)
    fill(wall, bc)
    wd = wall.dense()
    y, r = ytop - 10, 0
    while y < ybot + 90:
        for x in range(-40, W + 40, 62):
            xx = x + (31 if r % 2 else 0)
            c = shade(bc, rng.uniform(-0.2, 0.18))
            rrect(xx, y, xx + 56, y + 27, 12, c, wd)
            rect(xx + 6, y + 5, xx + 49, y + 8, shade(c, 0.28), wd)
            rect(xx + 6, y + 22, xx + 51, y + 25, shade(c, -0.4), wd)
        y += 30
        r += 1
    cyl = [int(((abs(x * 255.0 / 1024 - 110) / 145.0) ** 2) * 190) for x in range(W)]
    dark = shade(bc, -0.7)
    for y, (x0, row) in wall.mask().items():
        a2 = int(y * 255.0 / 1024 * 0.35)
        al = [(a1 + a2 - a1 * a2 // 255) * c // 255 for a1, c in zip(cyl[x0:x0 + len(row)], row)]
        blend(y, x0, al, dark)
    # front rim (thick twisted cane)
    arc = [(cx + rx * math.cos(math.radians(a)), ytop + ry * math.sin(math.radians(a))) for a in range(0, 181, 3)]
    rim = Shape().line(arc, 34)
    shadow(rim, 10, 0, 10, 140 / 255.0)
    fill(rim, (214, 150, 80))
    rd = rim.dense()
    for a in range(0, 181, 5):
        x = cx + rx * math.cos(math.radians(a))
        y = ytop + ry * math.sin(math.radians(a))
        stroke([(x - 9, y - 12), (x + 9, y + 12)], (150, 90, 40), 3, rd)
        stroke([(x - 6, y - 14), (x + 12, y + 8)], (246, 190, 110), 3, rd)
    edge_shade(rim, (100, 50, 20), 0.5, 7)
    paw(420, 775, 62, 46, 8, rng)
    paw(610, 780, 62, 46, -8, rng)
    yarn(845, 890, 100, (214, 66, 76), rng, 320, thread_to=(690, 812))
    yarn(150, 930, 52, (246, 214, 150), rng, 180)


def vignette():
    tab = [max(0, int((min(255.0, d / 768.0 * 255.0) - 110) * 84 / 145.0)) for d in range(1300)]
    dx2 = [(x - 512) ** 2 for x in range(W)]
    for y in range(W):
        dy2 = (y - 512) ** 2
        blend(y, 0, [tab[int((a + dy2) ** 0.5)] for a in dx2], (70, 30, 15))


# -------------------------------------------------------------------- PNG
def encode():
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    planes = [RP, GP, BP]
    for attempt in range(3):
        raw = bytearray()
        prev = bytes(3 * W)
        row = bytearray(3 * W)
        for y in range(W):
            for i, pl in enumerate(planes):
                row[i::3] = pl[y * W:(y + 1) * W]
            cur = bytes(row)
            raw.append(2)  # PNG filter type 2 = "Up" (each byte minus the byte above)
            raw += bytes([(a - b) & 255 for a, b in zip(cur, prev)])
            prev = cur
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
        if len(data) <= 1_000_000:
            return data
        tb = bytes((i & (0xFF << (attempt + 1)) & 255) for i in range(256))  # posterize as a size safeguard
        planes = [bytearray(p.translate(tb)) for p in planes]
    return data


def main():
    rng = random.Random(11)
    background(rng)
    basket(rng)
    vignette()
    data = encode()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "entry.png"), "wb") as f:
            f.write(data)
    except OSError:
        pass
    try:  # best-effort local copy (the grader repo is read-only)
        local = os.path.join(HERE, "output")
        os.makedirs(local, exist_ok=True)
        with open(os.path.join(local, "entry.png"), "wb") as f:
            f.write(data)
    except OSError:
        pass


if __name__ == "__main__":
    main()

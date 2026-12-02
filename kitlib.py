"""Shared drawing helpers: shapes, fur strokes, eyes, kitten head, backgrounds.
Everything is procedural (Pillow only). No external assets."""
import math
import random
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageOps

W = 1024


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def shade(c, f):
    """f>0 lighter/warmer, f<0 darker/browner."""
    if f >= 0:
        return lerp(c, (255, 240, 215), min(1, f))
    return lerp(c, (55, 28, 14), min(1, -f))


class Shape:
    """Collects primitives, renders an antialiased L mask (2x supersampled)."""

    def __init__(self):
        self.ops = []

    def ell(self, cx, cy, rx, ry):
        self.ops.append(("e", cx, cy, rx, ry)); return self

    def poly(self, pts):
        self.ops.append(("p", pts)); return self

    def rpoly(self, pts, r):
        self.ops.append(("rp", pts, r)); return self

    def pie(self, cx, cy, rx, ry, a0, a1):
        self.ops.append(("pie", cx, cy, rx, ry, a0, a1)); return self

    def line(self, pts, w):
        self.ops.append(("l", pts, w)); return self

    def mask(self, ss=2):
        m = Image.new("L", (W * ss, W * ss), 0)
        d = ImageDraw.Draw(m)
        for o in self.ops:
            k = o[0]
            if k == "e":
                _, cx, cy, rx, ry = o
                d.ellipse([(cx - rx) * ss, (cy - ry) * ss, (cx + rx) * ss, (cy + ry) * ss], fill=255)
            elif k == "p":
                d.polygon([(x * ss, y * ss) for x, y in o[1]], fill=255)
            elif k == "rp":
                pts, r = o[1], o[2]
                d.polygon([(x * ss, y * ss) for x, y in pts], fill=255)
                n = len(pts)
                for i, (x, y) in enumerate(pts):
                    d.ellipse([(x - r) * ss, (y - r) * ss, (x + r) * ss, (y + r) * ss], fill=255)
                    x2, y2 = pts[(i + 1) % n]
                    d.line([(x * ss, y * ss), (x2 * ss, y2 * ss)], fill=255, width=int(2 * r * ss))
            elif k == "pie":
                _, cx, cy, rx, ry, a0, a1 = o
                d.pieslice([(cx - rx) * ss, (cy - ry) * ss, (cx + rx) * ss, (cy + ry) * ss], a0, a1, fill=255)
            elif k == "l":
                pts, w = o[1], o[2]
                sp = [(x * ss, y * ss) for x, y in pts]
                d.line(sp, fill=255, width=int(w * ss), joint="curve")
                for x, y in sp[:1] + sp[-1:]:
                    d.ellipse([x - w * ss / 2, y - w * ss / 2, x + w * ss / 2, y + w * ss / 2], fill=255)
        return m.resize((W, W), Image.LANCZOS)


def vgrad(c0, c1, y0=0, y1=W):
    g = Image.linear_gradient("L").resize((W, W))
    if y0 != 0 or y1 != W:
        g = g.point(lambda v: v)  # keep simple; full-range gradient
    return Image.composite(Image.new("RGB", (W, W), c1), Image.new("RGB", (W, W), c0), g)


def radial(c_in, c_out, cx=512, cy=512, scale=1.0):
    g = Image.radial_gradient("L").resize((int(W * 1.42 * scale), int(W * 1.42 * scale)))
    full = Image.new("L", (W, W), 255)
    full.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)))
    return Image.composite(Image.new("RGB", (W, W), c_out), Image.new("RGB", (W, W), c_in), full)


def bokeh(img, rng, n, region, cols, rmin=18, rmax=70, amin=35, amax=110, blur=1.5):
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = region
    for _ in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        r = rng.uniform(rmin, rmax)
        c = rng.choice(cols)
        a = rng.randint(amin, amax)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
        d.ellipse([x - r, y - r, x + r, y + r], outline=shade(c, 0.4) + (min(255, a + 50),), width=2)
    lay = lay.filter(ImageFilter.GaussianBlur(blur))
    img.paste(lay, (0, 0), lay)


def glow(img, mask_shape, color, alpha, blur):
    m = mask_shape.mask(1).filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha / 255))
    img.paste(color, (0, 0), m)


def vignette(img, strength=110, color=(70, 30, 15)):
    g = Image.radial_gradient("L").resize((int(W * 1.5), int(W * 1.5)))
    full = Image.new("L", (W, W), 255)
    full.paste(g, ((W - g.width) // 2, (W - g.height) // 2))
    full = full.point(lambda v: max(0, int((v - 110) * strength / 145)))
    img.paste(color, (0, 0), full)


def fur(layer, mask, bbox, base, n, L, ang_fn, rng, w=2, light=0.22, dark=0.2):
    tmp = layer.copy()
    d = ImageDraw.Draw(tmp)
    mp = mask.load()
    x0, y0, x1, y1 = bbox
    for _ in range(n):
        x = rng.uniform(x0, x1); y = rng.uniform(y0, y1)
        if not (0 <= x < W and 0 <= y < W) or mp[int(x), int(y)] < 128:
            continue
        a = ang_fn(x, y) + rng.gauss(0, 0.28)
        l = L * rng.uniform(0.55, 1.35)
        col = shade(base, rng.uniform(-dark, light))
        mx, my = x + math.cos(a) * l * 0.5, y + math.sin(a) * l * 0.5
        a2 = a + rng.uniform(-0.35, 0.35)
        ex, ey = mx + math.cos(a2) * l * 0.5, my + math.sin(a2) * l * 0.5
        d.line([(x, y), (mx, my), (ex, ey)], fill=col + (255,), width=w)
    layer.paste(tmp, (0, 0), mask)


def fuzz_edge(layer, mask, center, base, rng, n=2600, L=14, band=(40, 215)):
    """Little hairs poking out past the silhouette."""
    mb = mask.filter(ImageFilter.GaussianBlur(5)).load()
    d = ImageDraw.Draw(layer)
    cx, cy = center
    for _ in range(n):
        x = rng.uniform(0, W - 1); y = rng.uniform(0, W - 1)
        v = mb[int(x), int(y)]
        if not (band[0] < v < band[1]):
            continue
        a = math.atan2(y - cy, x - cx) + rng.gauss(0, 0.45)
        l = L * rng.uniform(0.5, 1.3)
        col = shade(base, rng.uniform(-0.2, 0.3))
        d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], fill=col + (235,), width=2)


def shade_edges(layer, mask, dark=(110, 55, 25), strength=0.75, radius=22):
    mb = mask.filter(ImageFilter.GaussianBlur(radius))
    a = ImageChops.multiply(ImageOps.invert(mb).point(lambda v: int(v * strength)), mask)
    layer.paste(dark, (0, 0), a)


def rim_light(layer, mask, color=(255, 226, 170), dx=14, dy=16, strength=0.55, blur=9):
    sh = ImageChops.offset(mask, dx, dy).filter(ImageFilter.GaussianBlur(blur))
    a = ImageChops.subtract(mask, sh).point(lambda v: int(min(255, v * 1.6) * strength))
    layer.paste(color, (0, 0), a)


def drop_shadow(img, mask, dx=14, dy=22, blur=22, alpha=120, color=(60, 25, 10)):
    m = ImageChops.offset(mask, dx, dy).filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha / 255))
    img.paste(color, (0, 0), m)


def eye(layer, cx, cy, r, iris_dark, iris_light, look=(0.0, 0.0), ss=4, tilt=0.0):
    """Big glossy kitten eye with layered highlights."""
    n = int(r * 2.8)
    S = n * ss
    p = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    c = S / 2
    R = r * ss
    ry = R * 1.07
    emask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(emask).ellipse([c - R, c - ry, c + R, c + ry], fill=255)
    liner = Image.new("L", (S, S), 0)
    ImageDraw.Draw(liner).ellipse([c - R * 1.07, c - ry * 1.07, c + R * 1.07, c + ry * 1.07], fill=255)
    p.paste((38, 20, 14, 255), (0, 0), liner)
    d = ImageDraw.Draw(p)
    steps = 36
    inner = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    di = ImageDraw.Draw(inner)
    for i in range(steps):
        t = i / (steps - 1)
        rr = R * (1 - 0.6 * t)
        col = lerp(iris_dark, iris_light, t ** 0.85)
        off = t * 0.16 * R
        di.ellipse([c - rr, c + off - rr * 1.02, c + rr, c + off + rr * 1.02], fill=col + (255,))
    # pupil
    px, py = c + look[0] * R * 0.18, c + look[1] * R * 0.18
    pr = R * 0.5
    di.ellipse([px - pr, py - pr * 1.04, px + pr, py + pr * 1.04], fill=(18, 10, 8, 255))
    # iris limbal darkening (soft ring)
    ring = Image.new("L", (S, S), 0)
    ImageDraw.Draw(ring).ellipse([c - R, c - ry, c + R, c + ry], fill=255)
    ring_in = ring.filter(ImageFilter.GaussianBlur(R * 0.18))
    edge_dark = ImageChops.subtract(ring, ring_in).point(lambda v: min(255, v * 2))
    inner.paste((30, 14, 8, 255), (0, 0), edge_dark.point(lambda v: int(v * 0.7)))
    # lid shadow crescent at top
    low = Image.new("L", (S, S), 0)
    ImageDraw.Draw(low).ellipse([c - R, c - ry + R * 0.34, c + R, c + ry + R * 0.34], fill=255)
    cres = ImageChops.subtract(ring, low).filter(ImageFilter.GaussianBlur(R * 0.06))
    inner.paste((20, 8, 6, 255), (0, 0), cres.point(lambda v: int(v * 0.8)))
    # lower warm bounce light (crescent)
    up = Image.new("L", (S, S), 0)
    ImageDraw.Draw(up).ellipse([c - R, c - ry - R * 0.22, c + R, c + ry - R * 0.22], fill=255)
    bounce = ImageChops.subtract(ring, up).filter(ImageFilter.GaussianBlur(R * 0.08))
    inner.paste(iris_light + (255,), (0, 0), bounce.point(lambda v: int(v * 0.5)))
    p.paste(inner, (0, 0), ImageChops.multiply(emask, inner.split()[3]))
    d = ImageDraw.Draw(p)
    # highlights
    hr = R * 0.27
    hx, hy = c - R * 0.33, c - R * 0.36
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(255, 255, 255, 255))
    h2 = R * 0.12
    x2, y2 = c + R * 0.34, c + R * 0.38
    d.ellipse([x2 - h2, y2 - h2, x2 + h2, y2 + h2], fill=(255, 252, 240, 235))
    h3 = R * 0.06
    x3, y3 = c + R * 0.12, c - R * 0.55
    d.ellipse([x3 - h3, y3 - h3, x3 + h3, y3 + h3], fill=(255, 255, 255, 220))
    # top liner stroke with a little wing
    d.arc([c - R * 1.08, c - ry * 1.08, c + R * 1.08, c + ry * 1.08], 195, 345, fill=(30, 15, 10, 255), width=int(R * 0.13))
    p = p.resize((n, n), Image.LANCZOS)
    if tilt:
        p = p.rotate(tilt, resample=Image.BICUBIC)
    layer.paste(p, (int(cx - n / 2), int(cy - n / 2)), p)


def hair_path(layer, mask, pts, color, width, rng, hairs=60, jitter=6):
    tmp = layer.copy()
    d = ImageDraw.Draw(tmp)
    d.line(pts, fill=color + (255,), width=width, joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=color + (255,))
    # feathered edges
    for _ in range(hairs):
        i = rng.randrange(len(pts) - 1)
        t = rng.random()
        x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t + rng.gauss(0, width * 0.45)
        y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t + rng.gauss(0, width * 0.45)
        a = rng.uniform(0, math.tau)
        l = jitter * rng.uniform(0.6, 1.4)
        d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], fill=shade(color, rng.uniform(-0.1, 0.15)) + (255,), width=2)
    layer.paste(tmp, (0, 0), mask)


def kitten_head(pal, R, seed, tilt=0.0, tongue=False, look=(0, 0.2), eye_r=0.29, eye_y=0.1):
    """Returns RGBA layer (1024x1024), head centred on (512,512), unit radius R."""
    rng = random.Random(seed)
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ox, oy = 512, 512

    def P(x, y):
        return (ox + x * R, oy + y * R)

    base = pal["base"]
    # ---- ears
    ear_masks = []
    for s in (-1, 1):
        outer = [P(s * 0.90, -0.30), P(s * 0.76, -1.06), P(s * 0.30, -0.72)]
        em = Shape().rpoly(outer, 0.10 * R).mask()
        ear_masks.append(em)
        layer.paste(base + (255,), (0, 0), em)
        fur(layer, em, (ox - R * 1.1, oy - R * 1.2, ox + R * 1.1, oy - R * 0.2), base, 700, 0.12 * R,
            lambda x, y, s=s: math.atan2(-(y - (oy - 0.2 * R)), (x - (ox + s * 0.5 * R))), rng, w=2)
        inner = [P(s * 0.88, -0.36), P(s * 0.77, -0.84), P(s * 0.42, -0.66)]
        im = Shape().rpoly(inner, 0.08 * R).mask()
        layer.paste(pal["ear"] + (255,), (0, 0), im)
        shade_edges(layer, im, dark=shade(pal["ear"], -0.35), strength=0.55, radius=0.06 * R)
        fur(layer, im, (ox - R, oy - R, ox + R, oy), pal["inner_fur"], 260, 0.12 * R,
            lambda x, y, s=s: math.atan2(-(y - (oy - 0.4 * R)), (x - (ox + s * 0.62 * R))), rng, w=1, light=0.2, dark=0.1)
        shade_edges(layer, em, dark=shade(base, -0.55), strength=0.5, radius=0.1 * R)
    # ---- head silhouette
    hs = Shape().ell(*P(0, 0.06), R * 1.0, R * 0.88).ell(*P(-0.66, 0.38), R * 0.47, R * 0.40).ell(*P(0.66, 0.38), R * 0.47, R * 0.40)
    hm = hs.mask()
    layer.paste(base + (255,), (0, 0), hm)
    bb = (ox - R * 1.15, oy - R * 0.9, ox + R * 1.15, oy + R * 0.9)
    ang = lambda x, y: math.atan2(y - (oy + 0.28 * R), x - ox)
    fur(layer, hm, bb, base, 4200, 0.17 * R, ang, rng, w=2, light=0.25, dark=0.22)
    fur(layer, hm, bb, base, 2200, 0.11 * R, ang, rng, w=1, light=0.3, dark=0.3)
    # tabby stripes
    for k, (x0, x1) in enumerate([(-0.0, 0.0), (-0.28, -0.34), (0.28, 0.34)]):
        pts = [P(x0, -0.90), P(x0 + (x1 - x0) * 0.4, -0.68), P(x1, -0.46 if k else -0.50)]
        hair_path(layer, hm, pts, pal["stripe"], int(0.075 * R), rng, hairs=70, jitter=0.07 * R)
    for s in (-1, 1):
        for j, yy in enumerate((0.05, 0.22, 0.38)):
            pts = [P(s * 1.02, yy), P(s * 0.86, yy + 0.02), P(s * (0.74 - 0.0 * j), yy + 0.0)]
            hair_path(layer, hm, pts, pal["stripe"], int(0.06 * R), rng, hairs=40, jitter=0.06 * R)
    # muzzle
    mz = Shape().ell(*P(-0.19, 0.46), R * 0.27, R * 0.2).ell(*P(0.19, 0.46), R * 0.27, R * 0.2).ell(*P(0, 0.68), R * 0.22, R * 0.14)
    mzm = mz.mask()
    mzs = ImageChops.multiply(mzm.filter(ImageFilter.GaussianBlur(0.04 * R)), hm)
    layer.paste(pal["muzzle"] + (255,), (0, 0), mzs)
    fur(layer, mzm, bb, pal["muzzle"], 1400, 0.1 * R, lambda x, y: math.atan2(y - (oy + 0.38 * R), x - ox), rng, w=1, light=0.15, dark=0.12)
    # chest / chin blaze
    # blush
    bl = Image.new("L", (W, W), 0)
    bd = ImageDraw.Draw(bl)
    for s in (-1, 1):
        x, y = P(s * 0.66, 0.40)
        bd.ellipse([x - 0.2 * R, y - 0.11 * R, x + 0.2 * R, y + 0.11 * R], fill=150)
    bl = ImageChops.multiply(bl.filter(ImageFilter.GaussianBlur(0.07 * R)), hm)
    layer.paste((255, 140, 140), (0, 0), bl)
    shade_edges(layer, hm, dark=shade(base, -0.5), strength=0.55, radius=0.16 * R)
    rim_light(layer, hm, strength=0.5)
    fuzz_edge(layer, hm, P(0, 0.1), base, rng, n=2800, L=0.1 * R)
    # ---- eyes
    for s in (-1, 1):
        ex, ey = P(s * 0.45, eye_y)
        eye(layer, ex, ey, eye_r * R, pal["iris_dark"], pal["iris_light"], look=look, tilt=s * -6)
    # eye-line sparkle shadow under brow
    # ---- nose + mouth
    nose = Shape().rpoly([P(-0.1, 0.30), P(0.1, 0.30), P(0, 0.41)], 0.028 * R).mask()
    layer.paste(pal["nose"] + (255,), (0, 0), nose)
    shade_edges(layer, nose, dark=shade(pal["nose"], -0.35), strength=0.5, radius=0.02 * R)
    d = ImageDraw.Draw(layer)
    nx, ny = P(-0.03, 0.315)
    d.ellipse([nx - 0.025 * R, ny - 0.012 * R, nx + 0.03 * R, ny + 0.02 * R], fill=(255, 235, 235, 200))
    lw = max(3, int(0.016 * R))
    mc = (95, 48, 40, 255)
    if tongue:
        tm = Shape().ell(*P(0, 0.62), R * 0.075, R * 0.085).mask()
        layer.paste((235, 110, 125, 255), (0, 0), tm)
        d.line([P(0, 0.62 - 0.06), P(0, 0.62 + 0.03)], fill=(190, 80, 95, 255), width=2)
    d.line([P(0, 0.41), P(0, 0.50)], fill=mc, width=lw)
    for s in (-1, 1):
        pts = []
        for i in range(13):
            t = i / 12
            x = s * 0.15 * t
            y = 0.495 + 0.075 * math.sin(t * math.pi * 0.8) - 0.03 * t * t
            pts.append(P(x, y))
        d.line(pts, fill=mc, width=lw, joint="curve")
    # whiskers
    wl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wl)
    for s in (-1, 1):
        for k, (ye, bend) in enumerate(((0.30, -0.10), (0.46, 0.0), (0.62, 0.12))):
            pts = []
            for i in range(14):
                t = i / 13
                x = s * (0.32 + 0.82 * t)
                y = 0.48 + (ye - 0.48) * t * 1.2 + bend * math.sin(t * math.pi * 0.9) * 0.5 + 0.08 * t * t
                pts.append(P(x, y))
            wd.line(pts, fill=(255, 247, 232, 215), width=2, joint="curve")
    layer.paste(wl, (0, 0), wl)
    if tilt:
        layer = layer.rotate(tilt, resample=Image.BICUBIC, center=(512, 512))
    return layer


def paste_layer(img, layer, cx, cy, shadow=True):
    dx, dy = int(cx - 512), int(cy - 512)
    if shadow:
        a = layer.split()[3]
        sh = a.filter(ImageFilter.GaussianBlur(20)).point(lambda v: int(v * 0.42))
        img.paste((60, 25, 10), (dx + 8, dy + 18), sh)
    img.paste(layer, (dx, dy), layer)


def paw(layer_img, cx, cy, rx, ry, pal, rng, angle=0.0, toes=True):
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    m = Shape().ell(cx, cy, rx, ry).ell(cx - rx * 0.1, cy + ry * 0.35, rx * 0.95, ry * 0.7).mask()
    lay.paste(pal["base"] + (255,), (0, 0), m)
    fur(lay, m, (cx - rx, cy - ry, cx + rx, cy + ry * 1.2), pal["base"], 650, 0.28 * rx, lambda x, y: math.pi / 2 + 0.2 * (x - cx) / rx, rng, w=2)
    if toes:
        d = ImageDraw.Draw(lay)
        for k in (-1, 0, 1):
            x = cx + k * rx * 0.42
            d.line([(x, cy + ry * 0.2), (x, cy + ry * 0.95)], fill=shade(pal["base"], -0.45) + (230,), width=3)
    shade_edges(lay, m, dark=shade(pal["base"], -0.5), strength=0.55, radius=0.3 * ry)
    rim_light(lay, m, strength=0.45, dx=8, dy=9, blur=5)
    if angle:
        lay = lay.rotate(angle, resample=Image.BICUBIC, center=(cx, cy))
    sh = lay.split()[3].filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.4))
    layer_img.paste((60, 25, 10), (4, 10), sh)
    layer_img.paste(lay, (0, 0), lay)


def yarn_ball(img, cx, cy, r, col, rng, thread_to=None):
    m = Shape().ell(cx, cy, r, r).mask()
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    lay.paste(col + (255,), (0, 0), m)
    tmp = lay.copy()
    d = ImageDraw.Draw(tmp)
    for _ in range(520):
        a = rng.uniform(0, math.pi)
        off = rng.uniform(-r, r)
        # wrapped strand = elliptical arc across the sphere at angle a
        tilt = a
        pts = []
        k = rng.uniform(0.25, 0.9)
        for i in range(24):
            t = -1 + 2 * i / 23
            x = t * r * 1.1
            y = off + k * r * 0.3 * math.sin(t * math.pi) * (1 if off > 0 else -1) * 0.0 + off * 0.0
            y = off * math.sqrt(max(0, 1 - t * t * 0.25)) + 0.18 * r * math.sin(t * math.pi * (1 + k)) * k
            pts.append((cx + x * math.cos(tilt) - y * math.sin(tilt), cy + x * math.sin(tilt) + y * math.cos(tilt)))
        d.line(pts, fill=shade(col, rng.uniform(-0.28, 0.3)) + (255,), width=rng.choice((3, 4, 5)))
    lay.paste(tmp, (0, 0), m)
    shade_edges(lay, m, dark=shade(col, -0.65), strength=0.9, radius=r * 0.5)
    rim_light(lay, m, color=(255, 215, 190), dx=int(r * 0.2), dy=int(r * 0.22), strength=0.7, blur=r * 0.1)
    hl = Image.new("L", (W, W), 0)
    ImageDraw.Draw(hl).ellipse([cx - r * 0.55, cy - r * 0.6, cx - r * 0.1, cy - r * 0.25], fill=120)
    lay.paste((255, 235, 220), (0, 0), ImageChops.multiply(hl.filter(ImageFilter.GaussianBlur(r * 0.12)), m))
    sh = Shape().ell(cx + r * 0.1, cy + r * 0.92, r * 1.0, r * 0.22).mask().filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.55))
    img.paste((55, 22, 10), (0, 0), sh)
    img.paste(lay, (0, 0), lay)
    if thread_to:
        pts = []
        x0, y0 = cx - r * 0.7, cy + r * 0.6
        x1, y1 = thread_to
        for i in range(40):
            t = i / 39
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t + math.sin(t * math.pi) * 60
            pts.append((x, y))
        d = ImageDraw.Draw(img)
        d.line([(x + 3, y + 5) for x, y in pts], fill=(90, 40, 25), width=6, joint="curve")
        d.line(pts, fill=col, width=6, joint="curve")
        d.line([(x - 1, y - 1) for x, y in pts], fill=shade(col, 0.3), width=2, joint="curve")


def vessel_wall(img, wall, rng, kind, cx, ytop, ybot, base_col):
    """Fill the vessel wall with a woven or glazed texture."""
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    lay.paste(base_col + (255,), (0, 0), wall)
    if kind == "weave":
        tmp = lay.copy()
        d = ImageDraw.Draw(tmp)
        rowh = 30
        y = ytop - 10
        r = 0
        while y < ybot + 90:
            for x in range(-40, W + 40, 62):
                xx = x + (31 if r % 2 else 0)
                c = shade(base_col, rng.uniform(-0.2, 0.18))
                d.rounded_rectangle([xx, y, xx + 56, y + rowh - 3], radius=12, fill=c + (255,))
                d.line([(xx + 6, y + 6), (xx + 48, y + 6)], fill=shade(c, 0.28) + (255,), width=3)
                d.line([(xx + 6, y + rowh - 7), (xx + 50, y + rowh - 7)], fill=shade(c, -0.4) + (255,), width=3)
            y += rowh
            r += 1
        lay.paste(tmp, (0, 0), wall)
    # cylinder shading
    gx = Image.linear_gradient("L").rotate(90).resize((W, W))
    side = ImageChops.multiply(wall, gx.point(lambda v: int(abs(v - 128) * 2 * 0.7) ** 1 if False else int(((abs(v - 110) / 145) ** 2) * 190)))
    lay.paste(shade(base_col, -0.7), (0, 0), side)
    bot = Image.linear_gradient("L").resize((W, W)).point(lambda v: int(v * 0.35))
    lay.paste(shade(base_col, -0.7), (0, 0), ImageChops.multiply(wall, bot))
    img.paste(lay, (0, 0), lay)

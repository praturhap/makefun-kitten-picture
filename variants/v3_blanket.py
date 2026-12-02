"""Variant 3: grey tabby kitten on a knit blanket, one paw batting a yarn ball."""
import random
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from kitlib import *

PAL = dict(base=(176, 156, 140), stripe=(88, 72, 66), muzzle=(246, 232, 216), ear=(240, 160, 168),
           inner_fur=(250, 232, 222), nose=(236, 134, 146), iris_dark=(110, 100, 20), iris_light=(226, 214, 90))


def knit(img, rng):
    base = (238, 188, 150)
    lay = Image.new("RGB", (W, W), shade(base, -0.15))
    d = ImageDraw.Draw(lay)
    for row in range(-1, 40):
        y = row * 27
        for col in range(-1, 52):
            x = col * 21 + (10 if row % 2 else 0)
            c = shade(base, rng.uniform(-0.12, 0.12))
            d.line([(x, y), (x + 10, y + 22)], fill=shade(c, -0.35), width=8)
            d.line([(x + 20, y), (x + 10, y + 22)], fill=shade(c, -0.35), width=8)
            d.line([(x, y), (x + 10, y + 22)], fill=c, width=6)
            d.line([(x + 20, y), (x + 10, y + 22)], fill=c, width=6)
            d.line([(x + 1, y - 1), (x + 8, y + 15)], fill=shade(c, 0.3), width=2)
    img.paste(lay, (0, 0))
    # folds: window light bands and soft shadow
    glow(img, Shape().poly([(0, 0), (700, 0), (300, 1024), (0, 1024)]), (255, 236, 190), 80, 60)
    glow(img, Shape().ell(900, 980, 400, 140), (110, 50, 40), 140, 60)


def render():
    rng = random.Random(37)
    img = Image.new("RGB", (W, W), (200, 130, 90))
    knit(img, rng)
    # softly out-of-focus bokeh across the top (background beyond blanket)
    bokeh(img, rng, 18, (0, 0, 1024, 260), [(255, 225, 160), (255, 190, 130), (255, 240, 200)], 22, 60, 35, 90, 3)
    # yarn ball
    yarn_ball(img, 790, 560, 108, (200, 70, 80), rng, thread_to=(640, 790))
    # body
    body = Shape().ell(560, 760, 330, 175).ell(780, 800, 160, 130).mask()
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    drop_shadow(img, body, dx=10, dy=24, blur=28, alpha=150)
    lay.paste(PAL["base"] + (255,), (0, 0), body)
    fur(lay, body, (230, 580, 950, 960), PAL["base"], 6000, 34, lambda x, y: math.atan2(y - 700, x - 380) * 0.4 + 0.2, rng, w=2)
    for i in range(6):
        x = 520 + i * 70
        hair_path(lay, body, [(x, 600 + 6 * i), (x + 18, 700), (x + 4, 810)], PAL["stripe"], 20, rng, hairs=50, jitter=14)
    shade_edges(lay, body, dark=(70, 50, 44), strength=0.75, radius=45)
    rim_light(lay, body, strength=0.5, dx=10, dy=18, blur=10)
    fuzz_edge(lay, body, (560, 780), PAL["base"], rng, n=3000, L=18)
    img.paste(lay, (0, 0), lay)
    # tail curling in front
    tail_pts = [(250, 880), (300, 940), (420, 975), (560, 970), (680, 940)]
    tm = Shape().line(tail_pts, 56).mask()
    tl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    tl.paste(PAL["base"] + (255,), (0, 0), tm)
    fur(tl, tm, (200, 850, 760, 1020), PAL["base"], 1800, 20, lambda x, y: 0.0, rng, w=2)
    for k in range(5):
        x = 330 + k * 70
        hair_path(tl, tm, [(x, 945 + (k % 2) * 4), (x + 8, 990)], PAL["stripe"], 14, rng, hairs=20, jitter=10)
    shade_edges(tl, tm, dark=(70, 50, 44), strength=0.7, radius=12)
    drop_shadow(img, tm, dx=0, dy=12, blur=12, alpha=130)
    img.paste(tl, (0, 0), tl)
    # head, big, tilted, looking up at camera
    head = kitten_head(PAL, 225, 3, tilt=-9, tongue=False, look=(0.3, -0.5), eye_r=0.3, eye_y=0.12)
    paste_layer(img, head, 400, 560)
    # raised paw toward yarn
    paw(img, 640, 690, 70, 52, PAL, rng, angle=-35)
    paw(img, 470, 835, 64, 48, PAL, rng, angle=4)
    vignette(img, 120)
    return img.convert("RGB")


if __name__ == "__main__":
    render().save("output/v3.png")

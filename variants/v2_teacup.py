"""Variant 2: cream-and-white kitten with a head tilt, peeking from a big mug, string-light bokeh."""
import random
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from kitlib import *

PAL = dict(base=(246, 226, 196), stripe=(214, 150, 92), muzzle=(255, 246, 232), ear=(246, 160, 165),
           inner_fur=(255, 236, 224), nose=(240, 140, 152), iris_dark=(30, 90, 110), iris_light=(130, 215, 205))


def render():
    rng = random.Random(23)
    img = radial((250, 190, 140), (150, 70, 70), 512, 380, 1.0)
    # string-light bokeh
    cols = [(255, 215, 130), (255, 170, 110), (255, 238, 190), (255, 150, 140), (255, 200, 90)]
    bokeh(img, rng, 18, (0, 20, 1024, 330), cols, 26, 78, 50, 140, 2.5)
    bokeh(img, rng, 30, (0, 20, 1024, 520), cols, 12, 36, 40, 120, 2)
    # shelf / table
    tab = Shape().poly([(0, 800), (1024, 780), (1024, 1024), (0, 1024)]).mask()
    img.paste(vgrad((176, 98, 70), (110, 52, 44)), (0, 0), tab.filter(ImageFilter.GaussianBlur(5)))
    glow(img, Shape().ell(512, 800, 600, 40), (255, 210, 160), 150, 25)
    cx, ytop, rx, ry, ybot, bx, by = 512, 690, 320, 82, 930, 250, 62
    wall = Shape().poly([(cx - rx, ytop), (cx + rx, ytop), (cx + bx, ybot), (cx - bx, ybot)]).ell(cx, ybot, bx, by).pie(cx, ytop, rx, ry, 0, 180).mask()
    inner = Shape().ell(cx, ytop, rx, ry).mask()
    drop_shadow(img, Shape().ell(cx, ybot + 22, bx + 90, by + 24).mask(), dx=0, dy=6, blur=24, alpha=180)
    # handle
    hand = Shape()
    for a in range(-80, 81, 4):
        hand.ops.append(("e", 0, 0, 0, 0))
    hm = Image.new("L", (W * 2, W * 2), 0)
    hd = ImageDraw.Draw(hm)
    hd.arc([(cx + rx - 60) * 2, (ytop + 60) * 2, (cx + rx + 130) * 2, (ytop + 270) * 2], -90, 90, fill=255, width=44 * 2)
    hm = hm.resize((W, W), Image.LANCZOS)
    hl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    hl.paste((236, 224, 205, 255), (0, 0), hm)
    shade_edges(hl, hm, dark=(150, 100, 80), strength=0.7, radius=8)
    img.paste(hl, (0, 0), hl)
    # cup interior
    back = Shape().ell(cx, ytop, rx + 12, ry + 12).mask()
    img.paste((240, 228, 210), (0, 0), back)
    img.paste((92, 44, 36), (0, 0), inner)
    # kitten: head peeks out
    body = Shape().ell(512, 720, 215, 150).mask()
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    lay.paste(PAL["base"] + (255,), (0, 0), body)
    fur(lay, body, (290, 560, 740, 880), PAL["base"], 2500, 26, lambda x, y: math.atan2(y - 600, x - 512), rng, w=2)
    shade_edges(lay, body, dark=(160, 100, 70), strength=0.7, radius=40)
    img.paste(lay, (0, 0), lay)
    head = kitten_head(PAL, 215, 9, tilt=11, tongue=True, look=(-0.5, -0.3), eye_r=0.3, eye_y=0.12)
    paste_layer(img, head, 512, 520)
    # cup front wall, glazed, with terracotta band and cream body
    vessel_wall(img, wall, rng, "glaze", cx, ytop, ybot, (240, 226, 204))
    band = Shape().poly([(cx - rx + 22, 770), (cx + rx - 22, 770), (cx + bx + 40, 830), (cx - bx - 40, 830)]).mask()
    band = ImageChops.multiply(band, wall)
    bl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    bl.paste((206, 98, 78, 255), (0, 0), band)
    gx = Image.linear_gradient("L").rotate(90).resize((W, W))
    bl.paste((70, 20, 20), (0, 0), ImageChops.multiply(band, gx.point(lambda v: int(((abs(v - 110) / 145) ** 2) * 190))))
    img.paste(bl, (0, 0), bl)
    # small hearts-like dots pattern (shapes only)
    dd = ImageDraw.Draw(img)
    for i in range(7):
        x = 330 + i * 60
        y = 880 - abs(i - 3) * -4 + 20
        r = 9
        dd.ellipse([x - r, y - r, x + r, y + r], fill=(206, 98, 78))
    # rim
    rim = Shape().line([(cx + rx * math.cos(math.radians(a)), ytop + ry * math.sin(math.radians(a))) for a in range(0, 181, 3)], 22).mask()
    rl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    rl.paste((250, 240, 224, 255), (0, 0), rim)
    shade_edges(rl, rim, dark=(170, 120, 90), strength=0.6, radius=5)
    img.paste(rl, (0, 0), rl)
    # paws over the rim
    paw(img, 405, 768, 56, 42, PAL, rng, angle=6)
    paw(img, 620, 772, 56, 42, PAL, rng, angle=-6)
    # steam
    st = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    for k, x0 in enumerate((820, 880)):
        pts = [(x0 + 20 * math.sin(i / 3 + k), 640 - i * 22) for i in range(10)]
        sd.line(pts, fill=(255, 245, 230, 90), width=14, joint="curve")
    st = st.filter(ImageFilter.GaussianBlur(9))
    img.paste(st, (0, 0), st)
    vignette(img, 110)
    return img.convert("RGB")


if __name__ == "__main__":
    render().save("output/v2.png")

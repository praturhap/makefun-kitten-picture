"""Variant 1: ginger tabby kitten peeking out of a woven basket, yarn ball, warm window light."""
import random
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from kitlib import *

PAL = dict(base=(232, 150, 70), stripe=(150, 78, 32), muzzle=(255, 232, 200), ear=(238, 150, 150),
           inner_fur=(255, 225, 190), nose=(236, 128, 140), iris_dark=(150, 90, 20), iris_light=(240, 200, 70))


def render():
    rng = random.Random(11)
    img = radial((255, 214, 150), (176, 92, 52), 400, 330, 1.0)
    # soft window
    sh = Shape().poly([(40, 40), (400, 40), (400, 470), (40, 470)])
    glow(img, sh, (255, 244, 205), 255, 30)
    d = ImageDraw.Draw(img)
    # window panes (blurred)
    pane = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pane)
    pd.rectangle([205, 40, 218, 470], fill=(255, 190, 120, 120))
    pd.rectangle([40, 250, 400, 262], fill=(255, 190, 120, 120))
    pane = pane.filter(ImageFilter.GaussianBlur(6))
    img.paste(pane, (0, 0), pane)
    # light shafts
    shafts = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shafts)
    sd.polygon([(120, 120), (420, 40), (1000, 760), (700, 900)], fill=(255, 236, 180, 70))
    sd.polygon([(300, 200), (520, 120), (1024, 560), (900, 700)], fill=(255, 236, 180, 50))
    shafts = shafts.filter(ImageFilter.GaussianBlur(26))
    img.paste(shafts, (0, 0), shafts)
    bokeh(img, rng, 26, (380, 20, 1000, 520), [(255, 230, 160), (255, 190, 120), (255, 245, 210), (255, 160, 100)])
    # floor
    floor = Shape().poly([(0, 760), (1024, 740), (1024, 1024), (0, 1024)]).mask()
    fl = vgrad((208, 130, 80), (140, 70, 40))
    img.paste(fl, (0, 0), floor.filter(ImageFilter.GaussianBlur(8)))
    # basket geometry
    cx, ytop, rx, ry, ybot, bx, by = 512, 720, 385, 92, 960, 310, 70
    wall = Shape().poly([(cx - rx, ytop), (cx + rx, ytop), (cx + bx, ybot), (cx - bx, ybot)]).ell(cx, ybot, bx, by).pie(cx, ytop, rx, ry, 0, 180).mask()
    inner = Shape().ell(cx, ytop, rx, ry).mask()
    drop_shadow(img, Shape().ell(cx, ybot + 20, bx + 60, by + 25).mask(), dx=0, dy=8, blur=26, alpha=170)
    # interior (dark) + back rim
    back = Shape().ell(cx, ytop, rx + 18, ry + 16).mask()
    img.paste((150, 92, 48), (0, 0), back)
    img.paste((70, 34, 20), (0, 0), inner)
    # kitten body (shoulders) and head
    body = Shape().ell(512, 700, 235, 190).mask()
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    lay.paste(PAL["base"] + (255,), (0, 0), body)
    fur(lay, body, (260, 520, 770, 900), PAL["base"], 3500, 30, lambda x, y: math.atan2(y - 600, x - 512), rng, w=2)
    shade_edges(lay, body, dark=(110, 50, 20), strength=0.7, radius=40)
    for dx in (-130, 0, 130):
        hair_path(lay, body, [(512 + dx, 560), (512 + dx * 1.15, 600), (512 + dx * 1.2, 650)], PAL["stripe"], 16, rng, hairs=40, jitter=12)
    lay2 = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    lay2.paste(lay, (0, 0), body)
    img.paste(lay, (0, 0), lay)
    head = kitten_head(PAL, 205, 5, tilt=-5, tongue=False, look=(0.5, -0.1))
    paste_layer(img, head, 512, 545)
    # warm bounce light on head from window
    # basket front wall
    rim_back = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    vessel_wall(img, wall, rng, "weave", cx, ytop, ybot, (196, 130, 68))
    # front rim (thick twisted cane)
    rim = Shape().line([(cx + rx * math.cos(math.radians(a)), ytop + ry * math.sin(math.radians(a))) for a in range(0, 181, 3)], 34).mask()
    rl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    rl.paste((214, 150, 80, 255), (0, 0), rim)
    rt = rl.copy()
    rd = ImageDraw.Draw(rt)
    for a in range(0, 181, 5):
        x = cx + rx * math.cos(math.radians(a)); y = ytop + ry * math.sin(math.radians(a))
        rd.line([(x - 9, y - 12), (x + 9, y + 12)], fill=(150, 90, 40, 255), width=3)
        rd.line([(x - 6, y - 14), (x + 12, y + 8)], fill=(246, 190, 110, 255), width=3)
    rl.paste(rt, (0, 0), rim)
    shade_edges(rl, rim, dark=(100, 50, 20), strength=0.5, radius=7)
    drop_shadow(img, rim, dx=0, dy=10, blur=10, alpha=140)
    img.paste(rl, (0, 0), rl)
    # paws over the rim
    paw(img, 420, 775, 62, 46, PAL, rng, angle=8)
    paw(img, 610, 780, 62, 46, PAL, rng, angle=-8)
    # yarn ball + thread
    yarn_ball(img, 845, 890, 100, (214, 66, 76), rng, thread_to=(690, 812))
    # tiny second ball (cream), left
    yarn_ball(img, 150, 930, 52, (246, 214, 150), rng)
    vignette(img, 120)
    return img.convert("RGB")


if __name__ == "__main__":
    render().save("output/v1.png")

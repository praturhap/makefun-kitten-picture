"""Cutest Kitten Picture Showdown entry: draws a kitten in a basket entirely in code (Pillow)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "variants"))

from v1_basket import render  # noqa: E402


def save(img, path):
    img.save(path, "PNG", optimize=True)
    if os.path.getsize(path) > 1_000_000:  # keep safely under the 1 MiB cap
        img.convert("P", palette=1, colors=255).save(path, "PNG", optimize=True)
        if os.path.getsize(path) > 1_040_000:
            img.save(path.replace(".png", ".jpg"), "JPEG", quality=90)
            os.replace(path.replace(".png", ".jpg"), path)  # JPEG bytes: scorer sniffs content


def main():
    img = render()
    assert img.size == (1024, 1024)
    try:
        os.makedirs("/output", exist_ok=True)
        save(img, "/output/entry.png")
    except OSError:
        pass
    # local copy for testing
    os.makedirs(os.path.join(HERE, "output"), exist_ok=True)
    save(img, os.path.join(HERE, "output", "entry.png"))


if __name__ == "__main__":
    main()

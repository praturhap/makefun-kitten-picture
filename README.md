# makefun-kitten-picture

[![make.fun · u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115?utm_source=github&utm_medium=readme&utm_campaign=u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![rank](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/praturhap/makefun-kitten-picture/rank.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![reward](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/praturhap/makefun-kitten-picture/reward.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115?utm_source=github&utm_medium=readme&utm_campaign=u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)

A ginger tabby kitten peeking out of a woven basket beside a ball of yarn, in warm window light.
Drawn entirely in code with Pillow (no AI image generation, no downloaded images, no network, no text).

- `main.py` writes a 1024x1024 PNG to `/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR`), plus a best-effort copy to `output/entry.png`.
- `kitlib.py` holds the shared helpers: layered fur strokes, glossy eyes, kitten head, bokeh, rim light.
- `variants/` holds the three scenes that were compared: basket (the winner), mug and knit blanket.

Run: `python3 main.py` (Pillow is vendored in `vendor/`, so nothing needs installing).

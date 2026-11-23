#!/usr/bin/env python3
"""Render the static Matrix-rain wallpaper that `my-green` shows behind terminals.

    uv run --with pillow python tools/make-matrix-rain.py

The layout paints it on the root node and `terminal_opacity` below 1 lets it
show through terminal text. Herdr paints a node background as a still image
(`paint()` in the app's window.rs adds `img()` without an id), so an animated
file would keep only its first frame: the wallpaper is deliberately a single
frame, dim enough to keep the terminals readable.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = (4, 8, 10)  # #04080A, the theme's own background: the glyphs fade into it.
HEAD = (232, 255, 240)
BODY = (57, 255, 20)
TAIL = (6, 58, 26)

GLYPHS_KANA = [chr(c) for c in range(0x30A1, 0x30F7)]  # katakana
GLYPHS_LATIN = list("0123456789") + list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + list(":;|/\\<>[]{}()=+-*")

FONTS = (
    "/usr/share/fonts/opentype/ipaexfont-gothic/ipaexg.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/Library/Fonts/Menlo.ttc",
    "C:/Windows/Fonts/consola.ttf",
)


def pick_font(explicit: str | None):
    for candidate in ([explicit] if explicit else []) + list(FONTS):
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit("no monospace font found; pass --font /path/to/font.ttf")


def covers(font, char: str) -> bool:
    """Whether the font draws `char` itself instead of a missing-glyph box."""
    size = int(font.size * 2)
    drawn = Image.new("L", (size, size), 0)
    missing = drawn.copy()
    ImageDraw.Draw(drawn).text((0, 0), char, font=font, fill=255)
    ImageDraw.Draw(missing).text((0, 0), "\ue000", font=font, fill=255)
    return drawn.getbbox() is not None and drawn.tobytes() != missing.tobytes()


def render(args) -> Image.Image:
    width, height = args.width, args.height
    cell_w, cell_h = args.cell_width, args.cell_height
    columns = max(1, width // cell_w)
    rows = height // cell_h + 2

    rng = random.Random(args.seed)
    font = ImageFont.truetype(pick_font(args.font), int(cell_h * 0.72))
    if args.glyphs == "katakana" or (args.glyphs == "auto" and covers(font, "\u30a2")):
        alphabet = GLYPHS_KANA
    else:
        alphabet = GLYPHS_LATIN

    glyphs = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(glyphs)

    def blend(a, b, t):
        return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

    for column in range(columns):
        if rng.random() > args.density:
            continue
        x = column * cell_w + cell_w // 2
        for _ in range(rng.randint(args.min_drops, args.max_drops)):
            # Spread heads over the whole height so the trail shape never repeats.
            head = rng.uniform(-rows, rows)
            length = rng.randint(args.min_length, args.max_length)
            for step in range(length):
                row = head - step
                y = int(row * cell_h)
                if y < -cell_h or y > height:
                    continue
                falloff = (1.0 - step / length) ** 2.6
                alpha = falloff * args.intensity
                if step == 0:
                    color = HEAD
                elif step == 1:
                    color = blend(HEAD, BODY, 0.55)
                    alpha *= 0.92
                elif step <= 3:
                    color = BODY
                    alpha *= 0.8
                else:
                    color = blend(BODY, TAIL, min(1.0, (step - 3) / max(1, length - 3)))
                    alpha *= 0.72
                if alpha <= 0.02:
                    continue
                glyph = rng.choice(alphabet)
                draw.text(
                    (x, y),
                    glyph,
                    font=font,
                    anchor="mm",
                    fill=(*color, int(alpha * 255)),
                )

    glow = glyphs.filter(ImageFilter.GaussianBlur(max(1.0, cell_w * 0.16)))
    glow.putalpha(glow.getchannel("A").point(lambda a: int(a * args.glow)))

    canvas = Image.new("RGBA", (width, height), (*BASE, 255))
    canvas = Image.alpha_composite(canvas, glow)
    canvas = Image.alpha_composite(canvas, glyphs)
    return canvas.convert("RGB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="backgrounds/matrix-rain.png", help="PNG to write")
    parser.add_argument("--width", type=int, default=2560, help="pixels wide")
    parser.add_argument("--height", type=int, default=1440, help="pixels tall")
    parser.add_argument("--cell-width", type=int, default=26, help="column pitch in px")
    parser.add_argument("--cell-height", type=int, default=32, help="row pitch in px")
    parser.add_argument("--seed", type=int, default=7, help="same seed, same image")
    parser.add_argument("--density", type=float, default=1.0, help="share of columns that rain (0..1)")
    parser.add_argument("--min-length", type=int, default=6, help="shortest trail, in cells")
    parser.add_argument("--max-length", type=int, default=18, help="longest trail, in cells")
    parser.add_argument("--min-drops", type=int, default=2, help="fewest drops in a column")
    parser.add_argument("--max-drops", type=int, default=4, help="most drops in a column")
    parser.add_argument("--intensity", type=float, default=0.95, help="overall glyph alpha (0..1)")
    parser.add_argument("--glow", type=float, default=0.5, help="blurred halo alpha multiplier")
    parser.add_argument("--glyphs", choices=("auto", "katakana", "latin"), default="auto", help="glyph alphabet; auto uses katakana when the font has it")
    parser.add_argument("--font", default=None, help="font to draw with; one with katakana (such as IPAexGothic) gives the classic look")
    args = parser.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    render(args).save(out, optimize=True)
    print(f"{out} ({args.width}x{args.height})")


if __name__ == "__main__":
    main()

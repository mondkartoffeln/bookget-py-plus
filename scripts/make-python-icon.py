"""Rebuild the Python版+ icon (Python-blue/yellow) and its browser favicon.

The book silhouette is the same shape as Bookget GO+, recoloured so the two
apps are distinguishable: warm Python yellow tile, deep Python blue book.
Run from the repository root: .venv/Scripts/python.exe scripts/make-python-icon.py
"""

from pathlib import Path

from PIL import Image, ImageChops, ImageOps

ROOT = Path(__file__).resolve().parent.parent
GO_ICON = ROOT.parent / "bookget-go-plus" / "assets" / "bookget.ico"
SOURCE = ROOT / "assets" / "bookget-pyplus.ico"


def build() -> Image.Image:
    source = GO_ICON if GO_ICON.exists() else SOURCE
    old = Image.open(source).convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    # The old white book is the only bright part of the blue icon. Use its
    # antialiased luminance as a mask, not a hard pixel threshold.
    luminance = ImageOps.grayscale(old.convert("RGB"))
    mask = luminance.point(lambda value: 0 if value < 125 else min(255, (value - 125) * 255 // 120))

    # Python's typical blue on a warm yellow tile; diagonal gradient gives the
    # small sizes enough depth without changing the book silhouette.
    background = Image.new("RGB", (256, 256))
    pixels = background.load()
    start, end = (255, 224, 82), (244, 176, 19)
    for y in range(256):
        for x in range(256):
            t = (x + y) / 510
            pixels[x, y] = tuple(round(start[i] + (end[i] - start[i]) * t) for i in range(3))
    blue = Image.new("RGB", (256, 256), (48, 105, 152))
    book = Image.composite(blue, background, mask)
    book_rgba = book.convert("RGBA")
    book_rgba.putalpha(old.getchannel("A"))
    return book_rgba


def main() -> None:
    icon = build()
    icon.save(SOURCE, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    for name in ("favicon.ico", "favicon.png"):
        target = ROOT / "ui" / "app" / name
        if name.endswith(".ico"):
            icon.save(target, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
        else:
            icon.resize((64, 64), Image.Resampling.LANCZOS).save(target, format="PNG")
    print("wrote", SOURCE)


if __name__ == "__main__":
    main()

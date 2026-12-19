"""Rebuild the Python版+ icon (GitLab orange palette) and its browser favicon.

The book silhouette is the same shape as Bookget GO+, but the tile uses the
three GitLab logo oranges (#FCA326, #FC6D26, #E24329) with a cream book.
Run from the repository root: .venv/Scripts/python.exe scripts/make-gitlab-icon.py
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

    # GitLab's logo orange family: golden orange -> orange -> red orange.
    background = Image.new("RGB", (256, 256))
    pixels = background.load()
    stops = [(252, 163, 38), (252, 109, 38), (226, 67, 41)]
    for y in range(256):
        for x in range(256):
            t = (x + y) / 510
            if t < 0.5:
                a, b, local = stops[0], stops[1], t * 2
            else:
                a, b, local = stops[1], stops[2], (t - 0.5) * 2
            pixels[x, y] = tuple(round(a[i] + (b[i] - a[i]) * local) for i in range(3))
    paper = Image.new("RGB", (256, 256), (255, 247, 237))
    book = Image.composite(paper, background, mask)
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

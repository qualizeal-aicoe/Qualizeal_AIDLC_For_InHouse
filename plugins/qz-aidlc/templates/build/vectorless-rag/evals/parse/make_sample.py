"""Draws the parse check's sample pages and writes them as an image-only PDF, the way a scanner would: no text layer,
one JPEG per page. The truth is evals/parse/truth.json. Needs Pillow, which the app itself does not:
    uv run --with pillow python evals/parse/make_sample.py
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
                         "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf") if Path(p).exists()), None)


def page(lines: list[str], table: dict | None, dpi: int = 200) -> Image.Image:
    img = Image.new("L", (int(8.27 * dpi), int(11.69 * dpi)), 255)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, int(dpi * 0.17)) if FONT else ImageFont.load_default()
    h = ImageFont.truetype(FONT, int(dpi * 0.24)) if FONT else f
    y = int(dpi * 0.9)
    x0 = int(dpi * 0.9)
    for i, line in enumerate(lines):
        d.text((x0, y), line, fill=0, font=h if i == 0 else f)
        y += int(dpi * (0.5 if i == 0 else 0.34))
    if table:
        y += int(dpi * 0.2)
        cols = [x0, x0 + int(dpi * 2.6), x0 + int(dpi * 4.4)]
        for r, row in enumerate([table["header"]] + table["rows"]):
            for c, cell in enumerate(row):
                d.text((cols[c], y), cell, fill=0, font=f)
            if r == 0:
                d.line((x0, y + int(dpi * 0.26), cols[-1] + int(dpi * 1.6), y + int(dpi * 0.26)), fill=0, width=2)
            y += int(dpi * 0.36)
        for line in table.get("after", []):
            y += int(dpi * 0.1)
            d.text((x0, y), line, fill=0, font=f)
            y += int(dpi * 0.34)
    return img


def main() -> int:
    truth = json.loads((HERE / "truth.json").read_text(encoding="utf-8"))
    imgs = [page(p["lines"], p.get("table")) for p in truth["pages"]]
    out = HERE / truth["file"]
    imgs[0].save(out, "PDF", save_all=True, append_images=imgs[1:], resolution=200, quality=55)
    print(f"{out.name}: {len(imgs)} pages, {out.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

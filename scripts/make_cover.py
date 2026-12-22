"""Generate docs/cover.png (3000x3000, what Apple Podcasts asks for). Run: python scripts/make_cover.py"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SIZE = 3000
NAVY, TILE, GOLD, WHITE = (14, 22, 58), (24, 40, 104), (233, 178, 64), (245, 245, 250)
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

img = Image.new("RGB", (SIZE, SIZE), NAVY)
d = ImageDraw.Draw(img)
cols, rows, pad, gap = 5, 5, 150, 40
w = (SIZE - 2 * pad - (cols - 1) * gap) / cols
h = (SIZE - 2 * pad - (rows - 1) * gap) / rows
for r in range(rows):
    for c in range(cols):
        x, y = pad + c * (w + gap), pad + r * (h + gap)
        d.rounded_rectangle([x, y, x + w, y + h], radius=36, fill=TILE)

d.rounded_rectangle([pad, 860, SIZE - pad, 2470], radius=60, fill=NAVY)
f_big = ImageFont.truetype(BOLD, 430)
f_small = ImageFont.truetype(BOLD, 130)
for text, font, y, color in (("TRIVIA", f_big, 1180, GOLD), ("TUTOR", f_big, 1700, WHITE)):
    d.text((SIZE / 2, y), text, font=font, fill=color, anchor="mm")
d.text((SIZE / 2, 2200), "KNOW EVERY ANSWER", font=f_small, fill=WHITE, anchor="mm")

out = Path(__file__).resolve().parent.parent / "docs" / "cover.png"
img.save(out, optimize=True)
print(out, out.stat().st_size // 1024, "KB")

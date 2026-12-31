"""Generate favicon.svg, favicon.ico, apple-touch-icon.png and the Open Graph image (1200x630).

    python tools/make_icons.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "sql")
IMG = os.path.join(ROOT, "assets", "img")
FONTS = os.path.join(ROOT, "assets", "fonts")
os.makedirs(IMG, exist_ok=True)
INK, PAPER, AMBER, TEAL = (23, 32, 41), (246, 243, 236), (242, 174, 107), (11, 93, 87)

svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#172029"/>
<path d="M15 22l11 10-11 10" fill="none" stroke="#f2ae6b" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M31 44h18" stroke="#7fd8cb" stroke-width="6" stroke-linecap="round"/></svg>
"""
open(os.path.join(IMG, "favicon.svg"), "w").write(svg)


def icon(size):
    s = 4
    im = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    S = size * s / 64
    d.rounded_rectangle([0, 0, size * s - 1, size * s - 1], radius=int(14 * S), fill=INK)
    w = int(6 * S)
    d.line([(15 * S, 22 * S), (26 * S, 32 * S), (15 * S, 42 * S)], fill=AMBER, width=w, joint="curve")
    for x, y in ((15, 22), (26, 32), (15, 42)):
        d.ellipse([x * S - w / 2, y * S - w / 2, x * S + w / 2, y * S + w / 2], fill=AMBER)
    d.line([(31 * S, 44 * S), (49 * S, 44 * S)], fill=(127, 216, 203), width=w)
    for x in (31, 49):
        d.ellipse([x * S - w / 2, 44 * S - w / 2, x * S + w / 2, 44 * S + w / 2], fill=(127, 216, 203))
    return im.resize((size, size), Image.LANCZOS)


icon(48).save(os.path.join(ROOT, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
apple = Image.new("RGB", (180, 180), INK)
apple.paste(icon(180), (0, 0), icon(180))
apple.save(os.path.join(IMG, "apple-touch-icon.png"))

# Open Graph image: Pillow cannot read woff2, so use DejaVu (always present) for a clean, legible card.
def font(name, size):
    for p in (f"/usr/share/fonts/truetype/dejavu/{name}.ttf", f"/usr/share/fonts/dejavu/{name}.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


og = Image.new("RGB", (1200, 630), PAPER)
d = ImageDraw.Draw(og)
for x in range(0, 1200, 32):
    d.line([(x, 0), (x, 630)], fill=(232, 226, 213))
for y in range(0, 630, 32):
    d.line([(0, y), (1200, y)], fill=(232, 226, 213))
og.paste(icon(120), (80, 80), icon(120))
d.text((80, 240), "SQL for", font=font("DejaVuSerif-Bold", 84), fill=INK)
d.text((80, 335), "Data Analysts", font=font("DejaVuSerif-Bold", 84), fill=TEAL)
d.text((82, 460), "Free course, beginner to job-ready. 87 lessons with a", font=font("DejaVuSans", 30), fill=(60, 66, 74))
d.text((82, 500), "live SQL editor, case studies, interview prep and an exam.", font=font("DejaVuSans", 30), fill=(60, 66, 74))
box = [760, 90, 1120, 330]
d.rounded_rectangle(box, radius=16, fill=INK)
mono = font("DejaVuSansMono", 24)
lines = [("SELECT", AMBER, " region,"), ("  SUM", (127, 216, 203), "(revenue)"), ("FROM", AMBER, " orders"), ("GROUP BY", AMBER, " region;")]
for i, (kw, col, rest) in enumerate(lines):
    y = 120 + i * 48
    d.text((790, y), kw, font=mono, fill=col)
    w = d.textlength(kw, font=mono)
    d.text((790 + w, y), rest, font=mono, fill=(232, 227, 215))
og.save(os.path.join(IMG, "og-image.png"), optimize=True)
print("icons written")

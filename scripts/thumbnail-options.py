"""Create four readable options from our actual board frame using Richard's template helper."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument("frame", type=Path)
p.add_argument("out", type=Path)
p.add_argument("--helper", required=True, type=Path)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
options = [
    ("A", "left", ["WHO", "BLUFFS", "BETTER?"], [120, 145, 135]),
    ("B", "left", ["CLAUDE", "vs", "CHATGPT"], [112, 88, 112]),
    ("C", "right", ["NO HEART.", "ALL BLUFF."], [100, 100]),
    ("D", "left", ["SAME CARDS.", "DIFFERENT", "BETS."], [90, 90, 125]),
]
for label, side, lines, sizes in options:
    spec = {
        "out": str((a.out / f"thumbnail-{label}.jpg").resolve()),
        "bg": str(a.frame.resolve()),
        "side": side,
        "shade": 200,
        "contrast": 1.15,
        "sat": 1.3,
        "maxw": 760,
        "top": 110,
        "lines": [
            {
                "text": text,
                "size": size,
                "color": "white" if i == 0 else "#FFD23F",
                "stroke": 8,
            }
            for i, (text, size) in enumerate(zip(lines, sizes, strict=True))
        ],
        "badge": {
            "text": "CLAUDE vs CHATGPT" if label != "B" else "AI POKER",
            "bg": "#235346",
            "fg": "white",
        },
    }
    path = a.out / f"{label}.json"
    path.write_text(json.dumps(spec, indent=2) + "\n")
    subprocess.run([sys.executable, str(a.helper), str(path)], check=True)
sheet = Image.new("RGB", (1280, 808), "#111a16")
draw = ImageDraw.Draw(sheet)
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 28)
for i, (label, *_) in enumerate(options):
    x = (i % 2) * 640
    y = (i // 2) * 404
    draw.text(
        (x + 18, y + 5),
        f"{label}  /  "
        + (
            "WHO BLUFFS BETTER?"
            if label == "A"
            else "MODEL SHOWDOWN"
            if label == "B"
            else "THE FLUSH STORY"
            if label == "C"
            else "PAIRED DEALS"
        ),
        font=font,
        fill="#d3b574",
    )
    thumb = Image.open(a.out / f"thumbnail-{label}.jpg").resize(
        (640, 360), Image.Resampling.LANCZOS
    )
    sheet.paste(thumb, (x, y + 44))
sheet.save(a.out / "thumbnail-options.png")
print(a.out / "thumbnail-options.png")

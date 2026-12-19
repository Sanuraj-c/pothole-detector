"""Draw the YOLO boxes on a few training images to check the labels.

Run:  python check_labels.py
Look at the pictures saved in data/check/
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw

IMG_DIR = Path("data/yolo/images/train")
LBL_DIR = Path("data/yolo/labels/train")
OUT = Path("data/check")
NAMES = ["D00 longitudinal", "D10 transverse", "D20 alligator", "D40 pothole"]
COLORS = ["orange", "yellow", "cyan", "red"]
HOW_MANY = 8

OUT.mkdir(parents=True, exist_ok=True)
random.seed(1)
# prefer images that actually have boxes
with_boxes = [p for p in LBL_DIR.glob("*.txt") if p.read_text().strip()]
for lbl in random.sample(with_boxes, min(HOW_MANY, len(with_boxes))):
    img = Image.open(IMG_DIR / f"{lbl.stem}.jpg").convert("RGB")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for line in lbl.read_text().split("\n"):
        c, xc, yc, bw, bh = line.split()
        c = int(c)
        xc, yc, bw, bh = float(xc) * w, float(yc) * h, float(bw) * w, float(bh) * h
        box = [xc - bw / 2, yc - bh / 2, xc + bw / 2, yc + bh / 2]
        draw.rectangle(box, outline=COLORS[c], width=4)
        draw.text((box[0] + 4, box[1] + 4), NAMES[c], fill=COLORS[c])
    img.save(OUT / f"{lbl.stem}.jpg")
print(f"Saved pictures to {OUT}")
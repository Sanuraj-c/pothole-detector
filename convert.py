"""Convert RDD2022 (Pascal VOC XML) to YOLO format.

Run from the project folder:  python convert.py
Reads  : data/raw/RDD2022/<Country>/...  (only images that have an XML label)
Writes : data/yolo/images/{train,val}  and  data/yolo/labels/{train,val}
"""
import random
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from PIL import Image

RAW = Path("data/raw/RDD2022")
OUT = Path("data/yolo")
# country -> how many labeled images to use (change these numbers if you like)
COUNTRIES = {"India": 1800, "Czech": 800}
CLASSES = ["D00", "D10", "D20", "D40"]   # D40 = pothole
VAL_FRACTION = 0.2
SEED = 42


def parse_xml(xml_path, img_path):
    """Return a list of YOLO label lines for one image."""
    root = ET.parse(xml_path).getroot()
    w = h = 0
    size = root.find("size")
    if size is not None:
        w = int(float(size.findtext("width", "0")))
        h = int(float(size.findtext("height", "0")))
    if w <= 0 or h <= 0:                      # fall back to the real image size
        with Image.open(img_path) as im:
            w, h = im.size
    lines = []
    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip()
        if name not in CLASSES:
            continue
        bb = obj.find("bndbox")
        if bb is None:
            continue
        x1 = float(bb.findtext("xmin")); y1 = float(bb.findtext("ymin"))
        x2 = float(bb.findtext("xmax")); y2 = float(bb.findtext("ymax"))
        x1, x2 = max(0.0, min(x1, w)), max(0.0, min(x2, w))
        y1, y2 = max(0.0, min(y1, h)), max(0.0, min(y2, h))
        if x2 <= x1 or y2 <= y1:              # skip broken boxes
            continue
        xc, yc = (x1 + x2) / 2 / w, (y1 + y2) / 2 / h
        bw, bh = (x2 - x1) / w, (y2 - y1) / h
        lines.append(f"{CLASSES.index(name)} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}")
    return lines


def main():
    random.seed(SEED)
    for split in ("train", "val"):
        (OUT / "images" / split).mkdir(parents=True, exist_ok=True)
        (OUT / "labels" / split).mkdir(parents=True, exist_ok=True)

    totals = {"train": Counter(), "val": Counter()}
    images_done = {"train": 0, "val": 0}

    for country, limit in COUNTRIES.items():
        cdir = RAW / country
        if not cdir.exists():
            print(f"!! folder not found: {cdir}")
            continue
        # find all jpgs by name, then every xml that has a matching jpg
        jpgs = {p.stem: p for p in cdir.rglob("*.jpg")}
        pairs = [(x, jpgs[x.stem]) for x in cdir.rglob("*.xml") if x.stem in jpgs]
        random.shuffle(pairs)
        pairs = pairs[:limit]
        n_val = int(len(pairs) * VAL_FRACTION)
        print(f"{country}: using {len(pairs)} labeled images "
              f"({len(pairs) - n_val} train / {n_val} val)")

        for i, (xml_path, img_path) in enumerate(pairs):
            split = "val" if i < n_val else "train"
            lines = parse_xml(xml_path, img_path)
            name = f"{country}_{img_path.stem}"
            shutil.copy2(img_path, OUT / "images" / split / f"{name}.jpg")
            (OUT / "labels" / split / f"{name}.txt").write_text("\n".join(lines))
            images_done[split] += 1
            for ln in lines:
                totals[split][CLASSES[int(ln.split()[0])]] += 1

    print("\nDone.")
    for split in ("train", "val"):
        print(f"{split}: {images_done[split]} images, boxes per class: "
              f"{dict(totals[split])}")


if __name__ == "__main__":
    main()
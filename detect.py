"""Run the trained YOLO model on a road photo.

Use from the app:   from detect import detect
Test from terminal: python detect.py samples/road1.jpg
"""
import sys
from pathlib import Path

from PIL import Image, ImageOps

from severity import (CLASS_LABELS, area_ratio, overall_severity,
                      severity_for_box)

MODEL_PATH = Path("models/best.pt")
CONF_THRESHOLD = 0.30   # ignore detections the model is less sure about
MIN_AREA = 0.002        # ignore tiny boxes (under 0.2% of the photo)

_model = None


def get_model():
    """Load the model once and reuse it."""
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Model not found: {MODEL_PATH}")
        from ultralytics import YOLO
        _model = YOLO(str(MODEL_PATH))
    return _model


def load_image(source):
    """Open a path or an uploaded file as an upright RGB image."""
    img = Image.open(source)
    img = ImageOps.exif_transpose(img)   # fix sideways phone photos
    return img.convert("RGB")


def detect(source, conf=CONF_THRESHOLD, min_area=MIN_AREA):
    """Detect damage in one photo.

    Returns a dict:
      detections : list of {code, label, confidence, box, area, severity}
      severity   : worst severity ('none', 'low', 'medium', 'high')
      annotated  : PIL image with boxes drawn
      image      : the original upright PIL image
    """
    img = load_image(source)
    w, h = img.size
    result = get_model()(img, conf=conf, verbose=False)[0]

    boxes = result.boxes.xyxy.tolist()
    confs = result.boxes.conf.tolist()
    classes = result.boxes.cls.tolist()

    detections = []
    for box, c, k in zip(boxes, confs, classes):
        code = result.names[int(k)]
        area = area_ratio(box, w, h)
        if area < min_area:
            continue
        sev, _ = severity_for_box(code, box, w, h)
        detections.append({
            "code": code,
            "label": CLASS_LABELS.get(code, code),
            "confidence": round(float(c), 3),
            "box": [round(v, 1) for v in box],
            "area": round(area, 4),
            "severity": sev,
        })

    annotated = Image.fromarray(result.plot()[:, :, ::-1])   # BGR -> RGB
    return {
        "detections": detections,
        "severity": overall_severity([d["severity"] for d in detections]),
        "annotated": annotated,
        "image": img,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python detect.py path/to/photo.jpg")
    out = detect(sys.argv[1])
    print("Overall severity:", out["severity"])
    for d in out["detections"]:
        print(f'  {d["label"]:20s} conf={d["confidence"]:.2f} '
              f'area={d["area"]:.1%} severity={d["severity"]}')
    out["annotated"].save("out.jpg")
    print("Saved out.jpg")
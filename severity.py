"""Rate how severe a detected road damage is: low, medium or high.

Severity is based on how much of the photo the damage covers (box area),
weighted by damage type. Big potholes and alligator cracks count more
than thin cracks.
"""

CLASS_LABELS = {
    "D00": "Longitudinal crack",
    "D10": "Transverse crack",
    "D20": "Alligator crack",
    "D40": "Pothole",
}

# how serious each damage type is (1.0 = most serious)
CLASS_WEIGHT = {"D40": 1.0, "D20": 0.8, "D00": 0.4, "D10": 0.4}

HIGH_SCORE = 0.03     # weighted area of 3% of the photo or more
MEDIUM_SCORE = 0.01   # 1% or more

ORDER = {"none": 0, "low": 1, "medium": 2, "high": 3}


def area_ratio(box, img_w, img_h):
    """Share of the photo covered by the box (0 to 1)."""
    x1, y1, x2, y2 = box
    return max(0.0, (x2 - x1) * (y2 - y1)) / float(img_w * img_h)


def severity_for_box(cls_code, box, img_w, img_h):
    """Return (severity, score) for one detected box."""
    score = area_ratio(box, img_w, img_h) * CLASS_WEIGHT.get(cls_code, 0.5)
    if score >= HIGH_SCORE:
        return "high", score
    if score >= MEDIUM_SCORE:
        return "medium", score
    return "low", score


def overall_severity(severities):
    """Worst severity in a list. 'none' if the list is empty."""
    worst = "none"
    for s in severities:
        if ORDER[s] > ORDER[worst]:
            worst = s
    return worst
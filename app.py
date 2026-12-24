"""RoadWatch (Flask version): web server.

Run with:  python app.py
Then open: http://127.0.0.1:5000
"""
import base64
import io
import json
import math
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory
from PIL import Image, UnidentifiedImageError

import db
from detect import detect
from gps import get_gps

UPLOAD_DIR = Path("uploads")
TMP_DIR = UPLOAD_DIR / "tmp"            # photos waiting to be submitted
TMP_DIR.mkdir(parents=True, exist_ok=True)

MAX_MB = 10
ALLOWED = {".jpg", ".jpeg", ".png"}
TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
db.init_db()


def clean_text(value, max_len):
    """Trim optional text from the form; return None if empty."""
    value = str(value or "").strip()[:max_len]
    return value or None


def remove_old_temp_files(max_age_seconds=3600):
    """Delete photos that were analysed but never submitted."""
    now = time.time()
    for p in TMP_DIR.iterdir():
        if now - p.stat().st_mtime > max_age_seconds:
            p.unlink(missing_ok=True)


@app.errorhandler(413)
def too_large(_):
    return jsonify(error=f"Photo is too large. Please use a photo under {MAX_MB} MB."), 413


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@app.post("/api/detect")
def api_detect():
    """Step 1: analyse a photo. Nothing is saved to the database yet."""
    photo = request.files.get("photo")
    if photo is None or not photo.filename:
        return jsonify(error="Please choose a photo."), 400
    if Path(photo.filename).suffix.lower() not in ALLOWED:
        return jsonify(error="Please use a JPG or PNG photo."), 400

    data = photo.read()
    try:
        Image.open(io.BytesIO(data)).verify()
    except (UnidentifiedImageError, OSError):
        return jsonify(error="That file is not a valid image."), 400

    try:
        result = detect(io.BytesIO(data))
    except Exception:
        app.logger.exception("Detection failed")
        return jsonify(error="Detection failed. Please try another photo."), 500

    remove_old_temp_files()
    location = get_gps(io.BytesIO(data))

    annotated = result["annotated"]
    annotated.thumbnail((1280, 1280))
    token = uuid.uuid4().hex
    annotated.save(TMP_DIR / f"{token}.jpg", quality=85)
    (TMP_DIR / f"{token}.json").write_text(json.dumps({
        "severity": result["severity"], "detections": result["detections"]}))

    buf = io.BytesIO()
    annotated.save(buf, "JPEG", quality=85)
    data_url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

    return jsonify(
        token=token,
        severity=result["severity"],
        detections=result["detections"],
        image=data_url,
        gps={"lat": location[0], "lon": location[1]} if location else None)


@app.post("/api/report")
def api_report():
    """Step 2: save the analysed photo as a report."""
    body = request.get_json(silent=True) or {}

    token = str(body.get("token", ""))
    if not TOKEN_RE.match(token):
        return jsonify(error="Invalid request."), 400
    meta_file = TMP_DIR / f"{token}.json"
    image_file = TMP_DIR / f"{token}.jpg"
    if not meta_file.exists() or not image_file.exists():
        return jsonify(error="This report was already submitted or has expired. "
                             "Please analyse the photo again."), 404

    try:
        lat, lon = float(body["lat"]), float(body["lon"])
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Please enter a valid location."), 400
    if not (math.isfinite(lat) and math.isfinite(lon)
            and -90 <= lat <= 90 and -180 <= lon <= 180):
        return jsonify(error="Latitude must be between -90 and 90, "
                             "and longitude between -180 and 180."), 400

    source = body.get("source")
    if source not in ("exif", "browser", "manual"):
        source = "manual"

    meta = json.loads(meta_file.read_text())
    dets = meta["detections"]
    if not dets:
        return jsonify(error="No damage was detected in this photo."), 400

    final_name = f"{datetime.now():%Y%m%d_%H%M%S}_{token[:8]}.jpg"
    image_file.replace(UPLOAD_DIR / final_name)
    meta_file.unlink(missing_ok=True)

    report_id = db.add_report(
        lat=lat, lon=lon, severity=meta["severity"],
        damage_type=", ".join(sorted({d["label"] for d in dets})),
        confidence=max(d["confidence"] for d in dets),
        num_detections=len(dets),
        image_path=str(UPLOAD_DIR / final_name),
        location_source=source,
        reporter_name=clean_text(body.get("name"), 80),
        reporter_phone=clean_text(body.get("phone"), 20))
    return jsonify(id=report_id)


@app.get("/api/reports")
def api_reports():
    """Public data for the map (no names or phone numbers)."""
    rows = db.get_reports()
    return jsonify([{
        "id": r["id"], "lat": r["lat"], "lon": r["lon"],
        "severity": r["severity"], "damage_type": r["damage_type"],
        "status": r["status"], "created_at": r["created_at"],
        "image": f"/uploads/{Path(r['image_path']).name}" if r["image_path"] else None,
    } for r in rows])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
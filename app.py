"""RoadWatch: citizen page.

Upload or take a road photo -> AI detects damage -> save report -> see the map.
Run with:  streamlit run app.py
"""
import hashlib
import html
import io
from datetime import datetime
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

import db
from detect import detect
from gps import get_gps

st.set_page_config(page_title="RoadWatch", layout="centered")

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)
DEFAULT_CENTER = (10.85, 76.27)        # Kerala; used when there are no reports
MAX_MB = 10
SEV_COLOR = {"low": "green", "medium": "orange", "high": "red"}

if "saved" not in st.session_state:
    st.session_state.saved = set()     # photos already submitted


@st.cache_data(show_spinner=False)
def run_detection(file_bytes):
    """Detect damage once per photo (cached, so reruns are instant)."""
    return detect(io.BytesIO(file_bytes))


def build_map(reports):
    """Folium map with one coloured marker per report."""
    points = [(r["lat"], r["lon"]) for r in reports
              if r["lat"] is not None and r["lon"] is not None]
    if points:
        centre = (sum(p[0] for p in points) / len(points),
                  sum(p[1] for p in points) / len(points))
        m = folium.Map(location=centre, zoom_start=12)
        if len(points) > 1:
            m.fit_bounds([[min(p[0] for p in points), min(p[1] for p in points)],
                          [max(p[0] for p in points), max(p[1] for p in points)]])
    else:
        m = folium.Map(location=DEFAULT_CENTER, zoom_start=7)

    for r in reports:
        if r["lat"] is None or r["lon"] is None:
            continue
        popup = (f"<b>{html.escape(r['damage_type'] or 'Road damage')}</b><br>"
                 f"Severity: {r['severity']}<br>Status: {r['status']}<br>"
                 f"{r['created_at']}")
        folium.Marker(
            [r["lat"], r["lon"]],
            popup=folium.Popup(popup, max_width=250),
            tooltip=f"{r['severity']} - {r['status']}",
            icon=folium.Icon(color=SEV_COLOR.get(r["severity"], "blue")),
        ).add_to(m)
    return m


st.title("RoadWatch")
st.caption("Report potholes and road damage. Upload a photo and the AI does the rest.")

# ---------------------------------------------------------------- report
st.header("Report road damage")
tab_upload, tab_camera = st.tabs(["Upload photo", "Take photo"])
with tab_upload:
    uploaded = st.file_uploader("Choose a road photo", type=["jpg", "jpeg", "png"])
with tab_camera:
    camera = st.camera_input("Take a photo")
photo = uploaded or camera

if photo is not None:
    data = photo.getvalue()
    fhash = hashlib.md5(data).hexdigest()

    if len(data) > MAX_MB * 1024 * 1024:
        st.error(f"Photo is too large. Please use a photo under {MAX_MB} MB.")
    else:
        with st.spinner("Detecting road damage..."):
            result = run_detection(data)
        st.image(result["annotated"], caption="Detection result")

        sev = result["severity"]
        dets = result["detections"]
        if sev == "none":
            st.info("No road damage detected in this photo. "
                    "Try a clearer, closer photo of the damaged road.")
        else:
            message = f"Severity: {sev.upper()}"
            {"high": st.error, "medium": st.warning, "low": st.success}[sev](message)
            st.dataframe(
                [{"Type": d["label"],
                  "Confidence": f"{d['confidence']:.0%}",
                  "Size in photo": f"{d['area']:.1%}",
                  "Severity": d["severity"]} for d in dets],
                hide_index=True)

            # ---- location: photo GPS first, manual as fallback
            exif = get_gps(io.BytesIO(data))
            if exif:
                st.success(f"Location found in the photo: {exif[0]:.5f}, {exif[1]:.5f}")
                lat0, lon0 = exif
            else:
                st.warning("This photo has no GPS location. Enter it below. "
                           "Tip: in Google Maps, long-press the spot and copy the numbers.")
                lat0, lon0 = DEFAULT_CENTER
            lat = st.number_input("Latitude", value=float(lat0), min_value=-90.0,
                                  max_value=90.0, format="%.6f", key=f"lat_{fhash}")
            lon = st.number_input("Longitude", value=float(lon0), min_value=-180.0,
                                  max_value=180.0, format="%.6f", key=f"lon_{fhash}")
            source = "exif" if exif and (lat, lon) == (lat0, lon0) else "manual"

            name = st.text_input("Your name (optional)", key=f"name_{fhash}")
            phone = st.text_input("Phone (optional)", key=f"phone_{fhash}")

            if st.button("Submit report", type="primary", key=f"submit_{fhash}"):
                if fhash in st.session_state.saved:
                    st.info("This photo was already submitted.")
                else:
                    path = UPLOAD_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{fhash[:8]}.jpg"
                    result["annotated"].save(path, quality=90)
                    rid = db.add_report(
                        lat=lat, lon=lon, severity=sev,
                        damage_type=", ".join(sorted({d["label"] for d in dets})),
                        confidence=max(d["confidence"] for d in dets),
                        num_detections=len(dets), image_path=str(path),
                        location_source=source,
                        reporter_name=name or None, reporter_phone=phone or None)
                    st.session_state.saved.add(fhash)
                    st.success(f"Report #{rid} submitted. Thank you!")

# ------------------------------------------------------------------- map
st.header("Reported damage map")
stats = db.get_stats()
c1, c2, c3 = st.columns(3)
c1.metric("Reports", stats["total"])
c2.metric("In progress", stats["by_status"]["In progress"])
c3.metric("Fixed", stats["by_status"]["Fixed"])

reports = db.get_reports()
if not reports:
    st.info("No reports yet. Be the first to report road damage.")
fmap = build_map(reports)
try:
    st_folium(fmap, height=450, use_container_width=True, returned_objects=[])
except TypeError:                      # older/newer streamlit-folium versions
    st_folium(fmap, height=450, width=700, returned_objects=[])
st.caption("Marker colour: red = high, orange = medium, green = low severity.")
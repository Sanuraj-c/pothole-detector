"""Read the GPS location stored inside a photo (EXIF data).

Most phone photos have it if "location tags" is on in the camera app.
Photos sent through WhatsApp or screenshots usually have none, so the
app falls back to browser location or manual entry.
"""
from PIL import Image

GPS_IFD = 0x8825   # EXIF block that holds the GPS tags


def _to_degrees(dms, ref):
    """Convert (degrees, minutes, seconds) to a decimal number."""
    deg = float(dms[0]) + float(dms[1]) / 60 + float(dms[2]) / 3600
    return -deg if ref in ("S", "W") else deg


def get_gps(source):
    """Return (lat, lon) from a photo, or None if it has no GPS data.

    `source` can be a file path or an uploaded file object.
    """
    try:
        if hasattr(source, "seek"):
            source.seek(0)
        img = Image.open(source)
        gps = img.getexif().get_ifd(GPS_IFD)
        if hasattr(source, "seek"):
            source.seek(0)               # leave the file ready for reuse
        if not gps or 2 not in gps or 4 not in gps:
            return None
        lat = _to_degrees(gps[2], gps.get(1, "N"))
        lon = _to_degrees(gps[4], gps.get(3, "E"))
    except Exception:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    if lat == 0 and lon == 0:            # some cameras write 0,0 when unknown
        return None
    return round(lat, 6), round(lon, 6)


def maps_link(lat, lon):
    """Google Maps link for a location (used in complaint emails)."""
    return f"https://www.google.com/maps?q={lat},{lon}"


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        sys.exit("Usage: python gps.py path/to/photo.jpg")
    loc = get_gps(sys.argv[1])
    if loc:
        print("GPS found:", loc)
        print(maps_link(*loc))
    else:
        print("No GPS data in this photo.")
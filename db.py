"""SQLite database for road damage reports."""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("reports.db")
STATUSES = ["Reported", "In progress", "Fixed"]


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the reports table if it does not exist."""
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at      TEXT NOT NULL,
                lat             REAL,
                lon             REAL,
                location_source TEXT,
                severity        TEXT NOT NULL,
                damage_type     TEXT,
                confidence      REAL,
                num_detections  INTEGER,
                image_path      TEXT,
                status          TEXT NOT NULL DEFAULT 'Reported',
                reporter_name   TEXT,
                reporter_phone  TEXT,
                notes           TEXT
            )
        """)


def add_report(lat, lon, severity, damage_type=None, confidence=None,
               num_detections=0, image_path=None, location_source="manual",
               reporter_name=None, reporter_phone=None, notes=None):
    """Save one report and return its id."""
    init_db()
    with _connect() as conn:
        cur = conn.execute(
            """INSERT INTO reports (created_at, lat, lon, location_source,
                   severity, damage_type, confidence, num_detections,
                   image_path, reporter_name, reporter_phone, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), lat, lon,
             location_source, severity, damage_type, confidence,
             num_detections, image_path, reporter_name, reporter_phone, notes))
        return cur.lastrowid


def get_reports(status=None, severity=None):
    """Return reports as a list of dicts, newest first."""
    init_db()
    query, args = "SELECT * FROM reports WHERE 1=1", []
    if status:
        query += " AND status = ?"
        args.append(status)
    if severity:
        query += " AND severity = ?"
        args.append(severity)
    query += " ORDER BY id DESC"
    with _connect() as conn:
        return [dict(r) for r in conn.execute(query, args).fetchall()]


def update_status(report_id, status):
    if status not in STATUSES:
        raise ValueError(f"Status must be one of {STATUSES}")
    with _connect() as conn:
        conn.execute("UPDATE reports SET status = ? WHERE id = ?",
                     (status, report_id))


def delete_report(report_id):
    with _connect() as conn:
        conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))


def get_stats():
    """Totals for the stats page."""
    init_db()
    with _connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
        by_status = {r[0]: r[1] for r in conn.execute(
            "SELECT status, COUNT(*) FROM reports GROUP BY status")}
        by_sev = {r[0]: r[1] for r in conn.execute(
            "SELECT severity, COUNT(*) FROM reports GROUP BY severity")}
    return {"total": total,
            "by_status": {s: by_status.get(s, 0) for s in STATUSES},
            "by_severity": {s: by_sev.get(s, 0) for s in ("low", "medium", "high")}}


if __name__ == "__main__":
    init_db()
    print("Database ready:", DB_PATH.resolve())
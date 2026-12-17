"""SQLite-backed persistence for saved candidate scan history."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Iterator
import uuid

from app.core.config import get_settings
from app.services.extraction.application_form import fill_address_street
from app.schemas.scan import (
    SaveScanRequest,
    ScanHistoryDetail,
    ScanHistorySummary,
    ScanReport,
)


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS scan_records (
            id TEXT PRIMARY KEY,
            candidate_name TEXT NOT NULL,
            email TEXT NOT NULL,
            job_title TEXT NOT NULL,
            filename TEXT NOT NULL,
            score INTEGER NOT NULL,
            ats_passed INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'new',
            notes TEXT NOT NULL DEFAULT '',
            report_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    # Safe additive migration for pre-existing databases
    existing_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(scan_records)").fetchall()
    }
    if "status" not in existing_cols:
        conn.execute("ALTER TABLE scan_records ADD COLUMN status TEXT NOT NULL DEFAULT 'new'")
    if "notes" not in existing_cols:
        conn.execute("ALTER TABLE scan_records ADD COLUMN notes TEXT NOT NULL DEFAULT ''")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_scan_records_created_at ON scan_records(created_at DESC)"
    )
    conn.commit()


_API_ROOT = Path(__file__).resolve().parents[2]


def _resolve_db_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else _API_ROOT / path


@contextmanager
def _get_conn(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    resolved = _resolve_db_path(db_path or get_settings().history_db_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        _ensure_schema(conn)
        yield conn
    finally:
        conn.close()


def _extract_info_value(report: ScanReport, label: str) -> str:
    for row in report.info:
        if row.label == label:
            return row.value
    return ""


def save_scan_record(
    payload: SaveScanRequest,
    db_path: str | None = None,
) -> ScanHistorySummary:
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    candidate_name = (
        payload.candidate_name.strip()
        or _extract_info_value(payload.report, "ชื่อผู้สมัคร")
        or "ไม่ระบุชื่อ"
    )
    email = payload.email.strip() or _extract_info_value(payload.report, "อีเมล") or "-"
    job_title = payload.job_title.strip() or "ไม่ระบุตำแหน่ง"
    filename = payload.filename.strip() or "resume"

    with _get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO scan_records
                (id, candidate_name, email, job_title, filename, score, ats_passed, status, notes, report_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                candidate_name,
                email,
                job_title,
                filename,
                int(payload.report.score),
                1 if payload.report.atsPassed else 0,
                payload.status,
                payload.notes.strip(),
                payload.report.model_dump_json(),
                created_at,
            ),
        )
        conn.commit()

    return ScanHistorySummary(
        id=record_id,
        candidate_name=candidate_name,
        email=email,
        job_title=job_title,
        filename=filename,
        score=payload.report.score,
        atsPassed=payload.report.atsPassed,
        status=payload.status,
        notes=payload.notes.strip(),
        created_at=created_at,
    )


def list_scan_records(
    query: str = "",
    job_title: str = "",
    status_filter: str = "",
    limit: int = 100,
    db_path: str | None = None,
) -> list[ScanHistorySummary]:
    clauses: list[str] = []
    params: list[object] = []

    q = query.strip().lower()
    if q:
        like = f"%{q}%"
        clauses.append(
            "(LOWER(candidate_name) LIKE ? OR LOWER(email) LIKE ? OR LOWER(filename) LIKE ? OR LOWER(job_title) LIKE ? OR LOWER(notes) LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    jt = job_title.strip()
    if jt:
        clauses.append("job_title = ?")
        params.append(jt)

    st = status_filter.strip()
    if st:
        clauses.append("status = ?")
        params.append(st)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT id, candidate_name, email, job_title, filename, score, ats_passed, status, notes, created_at
        FROM scan_records
        {where_sql}
        ORDER BY created_at DESC
        LIMIT ?
    """
    params.append(max(1, min(limit, 500)))

    with _get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()

    return [
        ScanHistorySummary(
            id=row["id"],
            candidate_name=row["candidate_name"],
            email=row["email"],
            job_title=row["job_title"],
            filename=row["filename"],
            score=int(row["score"]),
            atsPassed=bool(row["ats_passed"]),
            status=row["status"] or "new",
            notes=row["notes"] or "",
            created_at=row["created_at"],
        )
        for row in rows
    ]


def get_scan_record(
    scan_id: str,
    db_path: str | None = None,
) -> ScanHistoryDetail | None:
    with _get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM scan_records WHERE id = ?",
            (scan_id,),
        ).fetchone()

    if row is None:
        return None

    report = ScanReport.model_validate(json.loads(row["report_json"]))
    fill_address_street(report.applicationForm)
    return ScanHistoryDetail(
        id=row["id"],
        candidate_name=row["candidate_name"],
        email=row["email"],
        job_title=row["job_title"],
        filename=row["filename"],
        score=int(row["score"]),
        atsPassed=bool(row["ats_passed"]),
        status=row["status"] or "new",
        notes=row["notes"] or "",
        created_at=row["created_at"],
        report=report,
    )


def update_scan_record(
    scan_id: str,
    status: str | None = None,
    notes: str | None = None,
    db_path: str | None = None,
) -> ScanHistorySummary | None:
    updates: list[str] = []
    params: list[object] = []
    if status is not None:
        updates.append("status = ?")
        params.append(status)
    if notes is not None:
        updates.append("notes = ?")
        params.append(notes.strip())

    with _get_conn(db_path) as conn:
        if updates:
            params.append(scan_id)
            conn.execute(f"UPDATE scan_records SET {', '.join(updates)} WHERE id = ?", params)
            conn.commit()
        row = conn.execute(
            "SELECT id, candidate_name, email, job_title, filename, score, ats_passed, status, notes, created_at "
            "FROM scan_records WHERE id = ?",
            (scan_id,),
        ).fetchone()

    if row is None:
        return None
    return ScanHistorySummary(
        id=row["id"],
        candidate_name=row["candidate_name"],
        email=row["email"],
        job_title=row["job_title"],
        filename=row["filename"],
        score=int(row["score"]),
        atsPassed=bool(row["ats_passed"]),
        status=row["status"] or "new",
        notes=row["notes"] or "",
        created_at=row["created_at"],
    )


def delete_scan_record(
    scan_id: str,
    db_path: str | None = None,
) -> bool:
    with _get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM scan_records WHERE id = ?", (scan_id,))
        conn.commit()
        return cur.rowcount > 0

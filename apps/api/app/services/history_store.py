"""MongoDB-backed persistence for saved candidate scan history (shared `scans` collection)."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING

from app.core.database import get_db
from app.schemas.scan import (
    SaveScanRequest,
    ScanHistoryDetail,
    ScanHistorySummary,
    ScanReport,
)
from app.services.extraction.application_form import fill_address_street


def _extract_info_value(report: ScanReport, label: str) -> str:
    for row in report.info:
        if row.label == label:
            return row.value
    return ""


def _to_oid(scan_id: str) -> ObjectId | None:
    try:
        return ObjectId(scan_id)
    except (InvalidId, TypeError):
        return None


def _iso_str(val: Any) -> str:
    if isinstance(val, datetime):
        if val.tzinfo is None:
            val = val.replace(tzinfo=timezone.utc)
        return val.isoformat()
    if isinstance(val, str) and val:
        return val
    return datetime.now(timezone.utc).isoformat()


def _doc_to_summary(doc: dict[str, Any]) -> ScanHistorySummary:
    return ScanHistorySummary(
        id=str(doc["_id"]),
        candidate_name=str(doc.get("candidate_name") or "ผู้สมัคร"),
        email=str(doc.get("email") or ""),
        job_title=str(doc.get("job_title") or ""),
        filename=str(doc.get("filename") or ""),
        score=int(doc.get("score") or 0),
        atsPassed=bool(doc.get("atsPassed", False)),
        status=doc.get("status") or "new",
        notes=str(doc.get("notes") or ""),
        created_at=_iso_str(doc.get("created_at")),
    )


def save_scan_record(
    payload: SaveScanRequest,
    db_path: str | None = None,
) -> ScanHistorySummary:
    now_dt = datetime.now(timezone.utc)
    candidate_name = (
        payload.candidate_name.strip()
        or _extract_info_value(payload.report, "ชื่อผู้สมัคร")
        or "ไม่ระบุชื่อ"
    )
    email = payload.email.strip() or _extract_info_value(payload.report, "อีเมล") or "-"
    job_title = payload.job_title.strip() or "ไม่ระบุตำแหน่ง"
    filename = payload.filename.strip() or "resume"

    doc = {
        "candidate_name": candidate_name,
        "email": email,
        "job_title": job_title,
        "filename": filename,
        "score": int(payload.report.score),
        "atsPassed": bool(payload.report.atsPassed),
        "status": payload.status,
        "notes": payload.notes.strip(),
        "report": payload.report.model_dump(),
        "created_at": now_dt,
        "updated_at": now_dt,
    }
    res = get_db()["scans"].insert_one(doc)
    doc["_id"] = res.inserted_id
    return _doc_to_summary(doc)


def list_scan_records(
    query: str = "",
    job_title: str = "",
    status_filter: str = "",
    limit: int = 100,
    db_path: str | None = None,
) -> list[ScanHistorySummary]:
    filt: dict[str, Any] = {}
    q = query.strip()
    if q:
        rx = {"$regex": re.escape(q), "$options": "i"}
        filt["$or"] = [
            {"candidate_name": rx},
            {"email": rx},
            {"filename": rx},
            {"job_title": rx},
            {"notes": rx},
        ]
    if job_title.strip():
        filt["job_title"] = job_title.strip()
    if status_filter.strip():
        filt["status"] = status_filter.strip()

    safe_limit = max(1, min(limit, 500))
    docs = (
        get_db()["scans"]
        .find(filt, {"report": 0})
        .sort("created_at", DESCENDING)
        .limit(safe_limit)
    )
    return [_doc_to_summary(d) for d in docs]


def get_scan_record(
    scan_id: str,
    db_path: str | None = None,
) -> ScanHistoryDetail | None:
    oid = _to_oid(scan_id)
    if oid is None:
        return None
    doc = get_db()["scans"].find_one({"_id": oid})
    if doc is None:
        return None

    report = ScanReport.model_validate(doc.get("report") or {})
    fill_address_street(report.applicationForm)
    summary = _doc_to_summary(doc)
    return ScanHistoryDetail(**summary.model_dump(), report=report)


def update_scan_record(
    scan_id: str,
    status: str | None = None,
    notes: str | None = None,
    db_path: str | None = None,
) -> ScanHistorySummary | None:
    oid = _to_oid(scan_id)
    if oid is None:
        return None
    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    if status is not None:
        updates["status"] = status
    if notes is not None:
        updates["notes"] = notes.strip()

    col = get_db()["scans"]
    col.update_one({"_id": oid}, {"$set": updates})
    doc = col.find_one({"_id": oid}, {"report": 0})
    if doc is None:
        return None
    return _doc_to_summary(doc)


def delete_scan_record(
    scan_id: str,
    db_path: str | None = None,
) -> bool:
    oid = _to_oid(scan_id)
    if oid is None:
        return False
    res = get_db()["scans"].delete_one({"_id": oid})
    return res.deleted_count > 0

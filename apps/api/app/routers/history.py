from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.scan import (
    SaveScanRequest,
    ScanHistoryDetail,
    ScanHistorySummary,
    UpdateScanStatusRequest,
)
from app.services.history_store import (
    delete_scan_record,
    get_scan_record,
    list_scan_records,
    save_scan_record,
    update_scan_record,
)

router = APIRouter()


@router.post("/scans", response_model=ScanHistorySummary, status_code=status.HTTP_201_CREATED)
def create_scan_history(payload: SaveScanRequest) -> ScanHistorySummary:
    return save_scan_record(payload)


@router.get("/scans", response_model=list[ScanHistorySummary])
def get_scan_history_list(
    q: str = Query("", description="Search by candidate name, email, filename, job title, or notes"),
    job_title: str = Query("", description="Filter by exact job title"),
    status_filter: str = Query("", alias="status", description="Filter by pipeline status"),
    limit: int = Query(100, ge=1, le=500),
) -> list[ScanHistorySummary]:
    return list_scan_records(
        query=q,
        job_title=job_title,
        status_filter=status_filter,
        limit=limit,
    )


@router.get("/scans/{scan_id}", response_model=ScanHistoryDetail)
def get_scan_history_detail(scan_id: str) -> ScanHistoryDetail:
    record = get_scan_record(scan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="ไม่พบประวัติการสแกนนี้")
    return record


@router.patch("/scans/{scan_id}", response_model=ScanHistorySummary)
def patch_scan_history_status(
    scan_id: str,
    payload: UpdateScanStatusRequest,
) -> ScanHistorySummary:
    updated = update_scan_record(
        scan_id=scan_id,
        status=payload.status,
        notes=payload.notes,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="ไม่พบประวัติการสแกนนี้")
    return updated


@router.delete("/scans/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_scan_history(scan_id: str) -> None:
    deleted = delete_scan_record(scan_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="ไม่พบประวัติการสแกนนี้")

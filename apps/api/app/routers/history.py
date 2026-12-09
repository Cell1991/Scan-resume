from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.scan import (
    SaveScanRequest,
    ScanHistoryDetail,
    ScanHistorySummary,
)
from app.services.history_store import (
    delete_scan_record,
    get_scan_record,
    list_scan_records,
    save_scan_record,
)

router = APIRouter()


@router.post("/scans", response_model=ScanHistorySummary, status_code=status.HTTP_201_CREATED)
def create_scan_history(payload: SaveScanRequest) -> ScanHistorySummary:
    return save_scan_record(payload)


@router.get("/scans", response_model=list[ScanHistorySummary])
def get_scan_history_list(
    q: str = Query("", description="Search by candidate name, email, filename, or job title"),
    job_title: str = Query("", description="Filter by exact job title"),
    limit: int = Query(100, ge=1, le=500),
) -> list[ScanHistorySummary]:
    return list_scan_records(query=q, job_title=job_title, limit=limit)


@router.get("/scans/{scan_id}", response_model=ScanHistoryDetail)
def get_scan_history_detail(scan_id: str) -> ScanHistoryDetail:
    record = get_scan_record(scan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="ไม่พบประวัติการสแกนนี้")
    return record


@router.delete("/scans/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_scan_history(scan_id: str) -> None:
    deleted = delete_scan_record(scan_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="ไม่พบประวัติการสแกนนี้")

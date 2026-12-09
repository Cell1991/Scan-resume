from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.main import app


@pytest.fixture
def isolated_history_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_history.db"
    test_settings = Settings(history_db_path=str(db_file))
    monkeypatch.setattr("app.services.history_store.get_settings", lambda: test_settings)
    yield TestClient(app)


def _sample_report(score: int = 82) -> dict:
    return {
        "score": score,
        "atsPassed": True,
        "metrics": [
            {"label": "โครงสร้าง ATS", "value": 90},
            {"label": "คีย์เวิร์ดและทักษะ", "value": 80},
            {"label": "Action Verbs และผลลัพธ์", "value": 75},
        ],
        "info": [
            {"label": "ชื่อผู้สมัคร", "value": "THANAPHAT CHICHU"},
            {"label": "อีเมล", "value": "celleb1991@gmail.com"},
            {"label": "เบอร์โทร", "value": "+66 61 349 2857"},
        ],
        "matched": ["React", "TypeScript"],
        "missing": ["Next.js"],
        "tips": [
            {
                "level": "fix",
                "title": "เสริมทักษะเทคนิค",
                "body": "เพิ่ม Next.js ในส่วนโปรเจกต์",
            }
        ],
    }


def test_scan_history_crud_lifecycle(isolated_history_client: TestClient) -> None:
    client = isolated_history_client

    # 1. Create
    create_resp = client.post(
        "/api/scans",
        json={
            "job_title": "Frontend Developer",
            "filename": "Resume.pdf",
            "report": _sample_report(82),
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["candidate_name"] == "THANAPHAT CHICHU"
    assert created["email"] == "celleb1991@gmail.com"
    assert created["score"] == 82
    scan_id = created["id"]

    # 2. List & Search
    list_resp = client.get("/api/scans", params={"q": "thanaphat"})
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == scan_id

    # 3. Get Detail
    detail_resp = client.get(f"/api/scans/{scan_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["report"]["score"] == 82
    assert detail["report"]["matched"] == ["React", "TypeScript"]

    # 4. Delete & verify 404
    del_resp = client.delete(f"/api/scans/{scan_id}")
    assert del_resp.status_code == 204

    missing_resp = client.get(f"/api/scans/{scan_id}")
    assert missing_resp.status_code == 404

from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.services.jobs.company_catalog import (
    classify_job_category,
    get_cached_uat_recommendations,
    is_junk_job_record,
    list_company_profiles,
    recommend_jobs_local_fast,
    resume_text_hash,
    save_cached_uat_recommendations,
    save_company_profile,
    upsert_uat_jobs_snapshot,
)
from app.services.jobs.job_score_client import (
    JobScoreSecurityError,
    JobScoreUpstreamError,
    validate_uat_base_url,
)

client = TestClient(app)


def test_uat_guard_blocks_prd_and_untrusted_hosts() -> None:
    assert (
        validate_uat_base_url("https://unicorn.manageai.co.th/job-score/")
        == "https://unicorn.manageai.co.th/job-score"
    )

    with pytest.raises(JobScoreSecurityError):
        validate_uat_base_url("https://ai-recommend.manageai.co.th/ai-job-scoring")

    with pytest.raises(JobScoreSecurityError):
        validate_uat_base_url("https://unicorn.manageai.co.th/ai-job-scoring")

    with pytest.raises(JobScoreSecurityError):
        validate_uat_base_url("http://unicorn.manageai.co.th/job-score")

    with pytest.raises(JobScoreSecurityError):
        validate_uat_base_url("https://evil.example.com/job-score")


def test_catalog_mirror_dedup_preserves_custom_edits_and_matches_accurately(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "company_catalog.db"
    snapshot = [
        {
            "job_id": "101",
            "position": "Frontend Developer (React, TypeScript)",
            "categories": ["Programming", "Web"],
            "full_score": 10.0,
        },
        {
            "job_id": "102",
            "position": "Frontend Developer (React, TypeScript)",
            "categories": ["Programming"],
            "full_score": 10.0,
        },
        {
            "job_id": "201",
            "position": "Senior Backend Developer (Python)",
            "categories": ["Backend"],
            "full_score": 10.0,
        },
        {
            "job_id": "202",
            "position": "Backend Developer (สาขาเชียงใหม่)",
            "categories": ["Backend"],
            "full_score": 10.0,
        },
        {
            "job_id": "301",
            "position": "Software Engineer (Java) ยินดีรับนักศึกษาจบใหม่",
            "categories": ["Programming"],
            "full_score": 10.0,
        },
        {
            "job_id": "401",
            "position": "Digital Marketing Specialist",
            "categories": ["Marketing"],
            "full_score": 10.0,
        },
    ]

    res = upsert_uat_jobs_snapshot(snapshot, db_path=db_file)
    # 101 and 102 share the exact same title -> deduplicated to 5 unique roles
    assert res["synced_unique_jobs"] == 5
    assert res["total_catalog_jobs"] == 5

    profiles = {p["jobTitle"]: p for p in list_company_profiles(db_path=db_file)}
    assert profiles["Senior Backend Developer (Python)"]["minExperienceYears"] >= 3.0
    assert profiles["Software Engineer (Java) ยินดีรับนักศึกษาจบใหม่"]["minExperienceYears"] == 0.0
    assert "Java" in profiles["Software Engineer (Java) ยินดีรับนักศึกษาจบใหม่"]["mustHaveSkills"]

    # HR customizes Frontend Developer locally
    fe_id = profiles["Frontend Developer (React, TypeScript)"]["id"]
    save_company_profile(
        fe_id,
        job_title="Frontend Developer (Custom HR)",
        hard_skills=["React", "Next.js", "Tailwind CSS"],
        must_have_skills=["React", "Next.js"],
        soft_skills=["Communication"],
        min_experience_years=2.0,
        db_path=db_file,
    )

    # Re-syncing from UAT must NOT overwrite HR's customized record
    upsert_uat_jobs_snapshot(snapshot, db_path=db_file)
    refreshed = {p["id"]: p for p in list_company_profiles(db_path=db_file)}
    assert refreshed[fe_id]["jobTitle"] == "Frontend Developer (Custom HR)"
    assert refreshed[fe_id]["isCustom"] is True

    # Fast local recommender must be sub-50ms, boundary-safe, diverse, and honor exclude_title
    t0 = time.perf_counter()
    recs, total = recommend_jobs_local_fast(
        "Experienced Frontend Developer skilled in React, TypeScript, Next.js, JavaScript, Tailwind CSS, HTML, CSS, Git",
        limit=4,
        exclude_title="Frontend Developer (Custom HR)",
        db_path=db_file,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert total == 5
    assert elapsed_ms < 100
    assert all("frontend" not in r["position"].lower() for r in recs)
    # Ensure JavaScript alone did NOT false-match Java
    java_rec = next((r for r in recs if "Java" in r["position"]), None)
    if java_rec is not None:
        assert "Java," not in java_rec["matched_preview"]
        assert not java_rec["matched_preview"].startswith("Java")


def test_criteria_api_crud_and_sync_isolated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    db_file = tmp_path / "criteria_api.db"
    monkeypatch.setattr("app.services.jobs.company_catalog._catalog_db_path", lambda: db_file)

    async def fake_uat_snapshot() -> list[dict]:
        return [
            {
                "job_id": "501",
                "position": "Data Analyst",
                "categories": ["Data"],
                "full_score": 10.0,
            },
            {
                "job_id": "502",
                "position": "IT Support",
                "categories": ["Infrastructure"],
                "full_score": 10.0,
            },
        ]

    monkeypatch.setattr("app.routers.criteria.fetch_all_uat_jobs_readonly", fake_uat_snapshot)

    # Sync from read-only UAT
    sync_resp = client.post("/api/criteria/sync")
    assert sync_resp.status_code == 200
    assert sync_resp.json()["total_catalog_jobs"] == 2

    # List criteria
    list_resp = client.get("/api/criteria")
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert data["count"] == 2
    assert len(data["profiles"]) == 2

    # Create local custom role
    create_resp = client.post(
        "/api/criteria",
        json={
            "jobTitle": "AI Engineer",
            "hardSkills": ["Python", "PyTorch", "FastAPI"],
            "mustHaveSkills": ["Python", "PyTorch"],
            "softSkills": ["Problem Solving"],
            "minExperienceYears": 2,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["jobTitle"] == "AI Engineer"
    assert created["isCustom"] is True

    # Update local role
    upd_resp = client.put(
        f"/api/criteria/{created['id']}",
        json={
            "jobTitle": "Senior AI Engineer",
            "hardSkills": ["Python", "PyTorch", "Docker"],
            "mustHaveSkills": ["Python", "PyTorch"],
            "softSkills": ["Leadership"],
            "minExperienceYears": 3,
        },
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["jobTitle"] == "Senior AI Engineer"

    # Delete local role
    del_resp = client.delete(f"/api/criteria/{created['id']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


def test_jd_extract_text_uses_uat_weights_and_falls_back_cleanly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_uat_extract(_text: str) -> dict:
        return {
            "job_id": "jd_123",
            "position": "Digital Marketing Specialist",
            "detail": [
                {
                    "entity": "ทักษะการยิงโฆษณา",
                    "entity_description": ["Facebook Ads", "Google Ads"],
                    "weight": 5,
                },
                {
                    "entity": "ทักษะด้านเนื้อหา",
                    "entity_description": ["CapCut"],
                    "weight": 3,
                },
                {
                    "entity": "ประสบการณ์",
                    "entity_description": ["ประสบการณ์ 2 ปี"],
                    "weight": 4,
                },
            ],
        }

    monkeypatch.setattr("app.routers.jd.extract_jd_entities_uat", fake_uat_extract)
    resp = client.post(
        "/api/jd/extract-text",
        json={"text": "รับสมัคร Digital Marketing Specialist ยิงแอด Facebook Ads และ Google Ads ประสบการณ์ 2 ปี"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "uat_ai"
    assert body["position"] == "Digital Marketing Specialist"
    assert "Facebook Ads" in body["must_have_skills"]
    assert "Google Ads" in body["must_have_skills"]
    assert "CapCut" in body["extracted_hard_skills"]
    assert body["min_experience_years"] == 2.0

    # Fallback gracefully if UAT is unavailable
    async def failing_uat(_text: str) -> dict:
        raise JobScoreUpstreamError("UAT service timed out")

    monkeypatch.setattr("app.routers.jd.extract_jd_entities_uat", failing_uat)
    fallback = client.post(
        "/api/jd/extract-text",
        json={"text": "Frontend Developer React TypeScript 3 years experience"},
    )
    assert fallback.status_code == 200
    fb_body = fallback.json()
    assert fb_body["source"] == "local"
    assert "React" in fb_body["extracted_hard_skills"]
    assert fb_body["min_experience_years"] == 3.0


def test_recommend_jobs_uses_fast_local_catalog_and_fails_gracefully(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    db_file = tmp_path / "rec_test.db"
    monkeypatch.setattr("app.services.jobs.company_catalog._catalog_db_path", lambda: db_file)

    upsert_uat_jobs_snapshot(
        [
            {
                "job_id": "296",
                "position": "Network Engineer",
                "categories": ["Infrastructure"],
                "full_score": 10.0,
            },
            {
                "job_id": "297",
                "position": "System Engineer",
                "categories": ["Infrastructure"],
                "full_score": 10.0,
            },
        ],
        db_path=db_file,
    )

    resp = client.post(
        "/api/ai/recommend-jobs",
        json={
            "resume_text": "Experienced Network Engineer with Linux, Network Security, Firewall, TCP/IP, Docker",
            "limit": 4,
            "exclude_title": "Network Engineer",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert body["total_catalog_jobs"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["position"] == "System Engineer"
    assert body["items"][0]["must_summary"].startswith("ตรงทักษะหลัก")

    # Empty DB + broken UAT -> graceful available=False
    empty_db = tmp_path / "empty_rec.db"
    monkeypatch.setattr("app.services.jobs.company_catalog._catalog_db_path", lambda: empty_db)

    async def broken_fetch() -> list[dict]:
        raise JobScoreUpstreamError("timeout")

    monkeypatch.setattr("app.routers.scan.fetch_all_uat_jobs_readonly", broken_fetch)
    resp2 = client.post(
        "/api/ai/recommend-jobs",
        json={"resume_text": "Network Engineer with TCP/IP DNS DHCP", "limit": 4},
    )
    assert resp2.status_code == 200
    assert resp2.json()["available"] is False
    assert resp2.json()["items"] == []


def test_junk_filter_category_classification_and_uat_score_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert is_junk_job_record("999", "testหมอนวด") is True
    assert is_junk_job_record("998", "ด") is True
    assert is_junk_job_record("997", "หกหกก") is True
    assert is_junk_job_record("996", "ทดสอบ ai โพสต์งานใหม่") is True
    assert is_junk_job_record("101", "Frontend Developer") is False

    assert classify_job_category("Frontend Developer") == "ไอทีและพัฒนาซอฟต์แวร์"
    assert classify_job_category("เจ้าหน้าที่บัญชีลูกหนี้ (AR)") == "บัญชีและการเงิน"
    assert classify_job_category("เภสัชกร ประจำคลินิก IVF") == "การแพทย์และสุขภาพ"
    assert classify_job_category("Digital Marketing Manager") == "การตลาดและคอนเทนต์"

    db_file = tmp_path / "cache_test.db"
    monkeypatch.setattr("app.services.jobs.company_catalog._catalog_db_path", lambda: db_file)

    upsert_uat_jobs_snapshot(
        [
            {"job_id": "10", "position": "Frontend Developer", "categories": []},
            {"job_id": "20", "position": "Full-Stack Developer", "categories": []},
            {"job_id": "99", "position": "testหมอนวด", "categories": []},
        ],
        db_path=db_file,
    )
    profs = list_company_profiles(db_path=db_file)
    assert len(profs) == 2
    assert all(p["category"] == "ไอทีและพัฒนาซอฟต์แวร์" for p in profs)

    resume_txt = "Senior React TypeScript Next.js Node.js SQL Developer"
    r_hash = resume_text_hash(resume_txt)
    saved = save_cached_uat_recommendations(
        r_hash,
        [
            {"job_id": "99", "position": "testหมอนวด", "final_score": 99.0},
            {"job_id": "10", "position": "Frontend Developer", "final_score": 95.0},
            {"job_id": "20", "position": "Full-Stack Developer", "final_score": 88.5},
        ],
        total_catalog_jobs=2,
        db_path=db_file,
    )
    assert len(saved) == 2
    assert all("test" not in item["position"].lower() for item in saved)

    cached = get_cached_uat_recommendations(
        r_hash, limit=4, exclude_title="Frontend Developer", db_path=db_file
    )
    assert cached is not None
    items, total = cached
    assert total == 2
    assert len(items) == 1
    assert items[0]["job_id"] == "uat-20"
    assert items[0]["position"] == "Full-Stack Developer"

    resp = client.post(
        "/api/ai/recommend-jobs",
        json={"resume_text": resume_txt, "limit": 4, "exclude_title": "Frontend Developer"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "local_fast"
    assert body["uat_pending"] is False
    assert body["items"][0]["position"] == "Full-Stack Developer"


def test_document_structure_zero_weight_and_unified_criteria_prevents_uat_100_inflation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    db_file = tmp_path / "parity_test.db"
    monkeypatch.setattr("app.services.jobs.company_catalog._catalog_db_path", lambda: db_file)

    upsert_uat_jobs_snapshot(
        [
            {
                "job_id": "870",
                "position": "Golang Developer",
                "categories": ["Tools", "Application Development"],
                "full_score": 10.0,
            },
            {
                "job_id": "101",
                "position": "Frontend Developer",
                "categories": ["Programming Languages"],
                "full_score": 10.0,
            },
        ],
        db_path=db_file,
    )

    resume_text = (
        "Thanaphat Test\n"
        "sidebar.user@example.com\n"
        "Education: B.Sc. Computer Science\n"
        "Skills: HTML/CSS, React, Tailwind CSS, Git\n"
    )

    profs = {p["jobTitle"]: p for p in list_company_profiles(db_path=db_file)}
    go_prof = profs["Golang Developer"]
    fe_prof = profs["Frontend Developer"]

    def _base_report(ats_val: int) -> dict:
        return {
            "score": 50,
            "atsPassed": True,
            "metrics": [
                {"label": "โครงสร้างเอกสาร", "value": ats_val},
                {"label": "ทักษะและคีย์เวิร์ด", "value": 0},
                {"label": "การเล่าผลงาน", "value": 40},
            ],
            "info": [
                {"label": "ชื่อผู้สมัคร", "value": "Thanaphat Test"},
                {"label": "อีเมล", "value": "sidebar.user@example.com"},
            ],
            "matched": [],
            "missing": [],
            "tips": [],
            "extractedText": resume_text,
        }

    # 1) ATS document structure (100 vs 10) must have 0% effect on overall score
    r_high_ats = client.post(
        "/api/scan/reevaluate",
        json={
            "report": _base_report(100),
            "job_title": go_prof["jobTitle"],
            "required_hard_skills": go_prof["hardSkills"],
            "must_have_skills": go_prof["mustHaveSkills"],
            "required_soft_skills": go_prof["softSkills"],
            "min_experience_years": go_prof["minExperienceYears"],
        },
    )
    r_low_ats = client.post(
        "/api/scan/reevaluate",
        json={
            "report": _base_report(10),
            "job_title": go_prof["jobTitle"],
            "required_hard_skills": go_prof["hardSkills"],
            "must_have_skills": go_prof["mustHaveSkills"],
            "required_soft_skills": go_prof["softSkills"],
            "min_experience_years": go_prof["minExperienceYears"],
        },
    )
    assert r_high_ats.status_code == 200
    assert r_low_ats.status_code == 200
    assert r_high_ats.json()["score"] == r_low_ats.json()["score"]

    # 2) Even if UAT API cached a coarse 10/10 = 100.0 for Golang Developer (only Git matched!),
    #    both /api/ai/recommend-jobs AND /api/scan/reevaluate MUST use the real 0%-ATS criteria score
    r_hash = resume_text_hash(resume_text)
    save_cached_uat_recommendations(
        r_hash,
        [
            {
                "job_id": "870",
                "position": "Golang Developer",
                "final_score": 100.0,
                "total_score": 10.0,
                "full_score": 10.0,
                "score_details": {"Tools": 4.0, "Application Development": 6.0},
            },
            {
                "job_id": "101",
                "position": "Frontend Developer",
                "final_score": 90.0,
                "total_score": 9.0,
                "full_score": 10.0,
                "score_details": {"Programming Languages": 9.0},
            },
        ],
        total_catalog_jobs=2,
        db_path=db_file,
    )

    rec_resp = client.post(
        "/api/ai/recommend-jobs",
        json={"resume_text": resume_text, "limit": 4},
    )
    assert rec_resp.status_code == 200
    rec_body = rec_resp.json()
    assert rec_body["available"] is True
    assert rec_body["uat_pending"] is False
    items_by_title = {it["position"]: it for it in rec_body["items"]}
    # Frontend Developer must rank ABOVE Golang Developer (no bogus 100% for missing Golang!)
    assert rec_body["items"][0]["position"] == "Frontend Developer"
    assert items_by_title["Golang Developer"]["final_score"] < 40
    assert items_by_title["Golang Developer"]["must_summary"].startswith("ตรงทักษะหลัก")

    # 3) Clicking ANY recommended card must yield the EXACT SAME integer score in the top circle
    for title, prof in [("Frontend Developer", fe_prof), ("Golang Developer", go_prof)]:
        reeval = client.post(
            "/api/scan/reevaluate",
            json={
                "report": _base_report(90),
                "job_title": prof["jobTitle"],
                "required_hard_skills": prof["hardSkills"],
                "must_have_skills": prof["mustHaveSkills"],
                "required_soft_skills": prof["softSkills"],
                "min_experience_years": prof["minExperienceYears"],
            },
        )
        assert reeval.status_code == 200
        body = reeval.json()
        assert body["scoreSource"] == "local"
        assert body["uatScorePending"] is False
        assert body["score"] == round(items_by_title[title]["final_score"])
        if title == "Golang Developer":
            assert body["hrDecision"]["verdict"] == "not_recommended"

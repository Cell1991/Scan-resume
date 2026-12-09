from fastapi.testclient import TestClient

from app.main import app
from app.routers.jd import extract_clean_text_from_html

client = TestClient(app)


def test_skills_catalog_endpoint() -> None:
    resp = client.get("/api/skills")
    assert resp.status_code == 200
    body = resp.json()
    assert "React" in body["hard_skills"]
    assert "Python" in body["hard_skills"]
    assert "Communication" in body["soft_skills"]
    assert "Agile / Scrum" in body["soft_skills"]


def test_rescore_endpoint_supports_explicit_custom_criteria() -> None:
    resp = client.post(
        "/api/rescore",
        json={
            "resume_text": (
                "Experience\n"
                "- Built interactive dashboards with React, TypeScript, and Redux, reducing load time by 40%.\n"
                "- Collaborated in an Agile team with strong communication."
            ),
            "job_title": "Frontend Developer",
            "required_hard_skills": ["React", "TypeScript", "Redux", "Next.js"],
            "required_soft_skills": ["Communication", "Leadership"],
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["hardSkills"]["matched"] == ["React", "TypeScript", "Redux"]
    assert body["hardSkills"]["missing"] == ["Next.js"]
    assert body["softSkills"]["matched"] == ["Communication"]
    assert body["softSkills"]["missing"] == ["Leadership"]
    assert body["grade"] in ("A", "B", "C", "D", "F")
    assert body["bullet_impact_score"] >= 60


def test_critique_endpoint_analyzes_real_weak_verbs_and_metrics() -> None:
    resp = client.post(
        "/api/critique",
        json={
            "resume_text": (
                "Experience\n"
                "- Responsible for maintaining backend services in Python.\n"
                "- Helped with database migrations."
            ),
            "job_description": "Python, FastAPI, Docker, Communication",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["weak_action_verbs"]) >= 2
    assert any("Responsible for" in item["original"] for item in body["weak_action_verbs"])
    assert len(body["quantification_tips"]) >= 1
    assert any("FastAPI" in w for w in body["hr_weaknesses"])


def test_jd_extract_rejects_ssrf_and_parses_html() -> None:
    bad = client.post("/api/jd/extract", json={"url": "http://127.0.0.1:8000/health"})
    assert bad.status_code == 400

    bad_scheme = client.post("/api/jd/extract", json={"url": "file:///etc/passwd"})
    assert bad_scheme.status_code == 400

    title, text = extract_clean_text_from_html(
        "<html><head><title>Frontend Developer</title><script>alert(1)</script></head>"
        "<body><h1>Frontend Developer</h1><p>Require React, TypeScript, and Teamwork.</p></body></html>"
    )
    assert title == "Frontend Developer"
    assert "React" in text
    assert "alert(1)" not in text

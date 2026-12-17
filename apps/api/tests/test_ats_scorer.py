from fastapi.testclient import TestClient

from app.main import app
from app.services.scoring.ats_scorer import compute_ats_match

client = TestClient(app)


def test_separates_hard_and_soft_skills_with_aliases() -> None:
    resume = """
    Developed microservices using Python, FastAPI, and Postgres.
    Collaborated in an Agile team with strong communication.
    """
    jd = """
    Requirements:
    - Python, FastAPI, PostgreSQL, Docker, Kubernetes (K8s)
    - Communication, Leadership, Agile
    """
    result = compute_ats_match(resume, jd)

    assert result.matched_hard_skills == ["FastAPI", "PostgreSQL", "Python"]
    assert result.missing_hard_skills == ["Docker", "Kubernetes"]
    assert result.matched_soft_skills == ["Agile / Scrum", "Communication"]
    assert result.missing_soft_skills == ["Leadership"]


def test_word_by_word_comparison_counts_frequency_and_status() -> None:
    resume = "Built Python Python FastAPI microservices for ecommerce checkout."
    jd = "Python Python Python FastAPI Docker checkout payment"

    result = compute_ats_match(resume, jd)
    by_kw = {item.keyword: item for item in result.keyword_comparison}

    assert by_kw["Python"].category == "hard_skill"
    assert by_kw["Python"].jd_count == 3
    assert by_kw["Python"].resume_count == 2
    assert by_kw["Python"].status == "partial"

    assert by_kw["FastAPI"].jd_count == 1
    assert by_kw["FastAPI"].resume_count == 1
    assert by_kw["FastAPI"].status == "matched"

    assert by_kw["Docker"].jd_count == 1
    assert by_kw["Docker"].resume_count == 0
    assert by_kw["Docker"].status == "missing"

    assert by_kw["checkout"].category == "keyword"
    assert by_kw["checkout"].status == "matched"
    assert by_kw["payment"].category == "keyword"
    assert by_kw["payment"].status == "missing"


def test_thai_word_by_word_tokenization_and_match_endpoint() -> None:
    resume = "พัฒนาแอปพลิเคชันด้วย Python และวิเคราะห์ข้อมูลยอดขาย พร้อมการสื่อสารที่ดี"
    jd = "ต้องการผู้มีทักษะ Python วิเคราะห์ข้อมูล การตลาด และภาวะผู้นำ"

    resp = client.post(
        "/api/match",
        json={"resume_text": resume, "job_description": jd},
    )
    assert resp.status_code == 200
    body = resp.json()

    assert "Python" in body["matched_hard_skills"]
    assert "Data Analysis" in body["matched_hard_skills"]
    assert "Leadership" in body["missing_soft_skills"]
    keywords = {item["keyword"]: item for item in body["keyword_comparison"]}
    assert "การตลาด" in keywords
    assert keywords["การตลาด"]["status"] == "missing"


def test_profile_links_do_not_count_as_skills() -> None:
    from app.services.scoring.ats_scorer import extract_all_resume_skills, match_explicit_criteria

    text = (
        "SOMCHAI JAIDEE | somchai@uni.ac.th | github.com/someone | https://gitlab.com/x/y\n"
        "Skills: HTML, CSS, Node.js, ASP.NET"
    )
    skills = extract_all_resume_skills(text)
    assert "Git" not in skills
    assert {"HTML/CSS", "Node.js", "C#"} <= set(skills)

    result = match_explicit_criteria(text, ["Git", "HTML"], [])
    assert result.missing_hard_skills == ["Git"]

    # A real mention still counts.
    assert "Git" in extract_all_resume_skills("Tools: Git, GitHub Actions")


def test_thai_skill_matches_even_when_ocr_drops_tone_marks() -> None:
    from app.services.scoring.ats_scorer import match_explicit_criteria

    # OCR read "การสื่อสาร" as "การสือสาร" (mai ek dropped)
    result = match_explicit_criteria("มีทักษะการสือสารและทำงานเป็นทีม", [], ["Communication"])
    assert result.matched_soft_skills == ["Communication"]

"""AI & Evidence-Based Resume Critique Engine.

Supports:
1. Gemini API (structured JSON output) when GEMINI_API_KEY is configured
2. OpenAI API (JSON mode) when OPENAI_API_KEY is configured
3. Deterministic evidence-based fallback analyzing actual resume bullets,
   Harvard Action Verbs, and Google XYZ quantification when no API key is set.
"""

import json
import re
import httpx

from app.core.config import get_settings
from app.schemas.scan import ActionVerbSuggestion, CritiqueResult
from app.services.ats_scorer import (
    METRIC_RE,
    WEAK_ACTION_PHRASES,
    compute_ats_match,
    evaluate_bullet_impact,
)
from app.services.section_parser import extract_bullets, segment_sections

WEAK_VERB_REPLACEMENTS: dict[str, str] = {
    "responsible for": "Spearheaded / Managed",
    "helped with": "Collaborated on / Accelerated",
    "worked on": "Engineered / Delivered",
    "assisted with": "Supported and streamlined",
    "duties included": "Executed / Owned",
    "รับผิดชอบ": "บริหารจัดการ / วางแผนและดำเนินงาน",
    "ช่วยทำ": "ร่วมพัฒนาและผลักดัน",
    "มีหน้าที่": "รับผิดชอบหลักในการพัฒนา",
}

_CRITIQUE_SYSTEM_PROMPT = (
    "You are an experienced technical recruiter and ATS specialist. "
    "Evaluate the resume against the job description using the Harvard Mignone Center "
    "Action Verbs standard and Google XYZ formula (Accomplished [X] as measured by [Y], by doing [Z]). "
    "Return ONLY valid JSON matching this exact schema: "
    '{"weak_action_verbs":[{"original":"...","suggestion":"..."}],'
    '"quantification_tips":["..."],'
    '"hr_strengths":["..."],'
    '"hr_weaknesses":["..."]}. '
    "Write concise, actionable feedback in Thai."
)


async def generate_hr_critique(
    resume_text: str,
    job_description: str,
) -> CritiqueResult:
    """Generate structured HR & bullet critique via LLM, or deterministic fallback."""
    settings = get_settings()

    if settings.llm_provider.lower() == "openai" and settings.openai_api_key:
        try:
            return await _call_openai(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                resume_text=resume_text,
                job_description=job_description,
            )
        except Exception:
            pass

    if settings.gemini_api_key:
        try:
            return await _call_gemini(
                api_key=settings.gemini_api_key,
                model=settings.gemini_model,
                resume_text=resume_text,
                job_description=job_description,
            )
        except Exception:
            pass

    if settings.openai_api_key:
        try:
            return await _call_openai(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                resume_text=resume_text,
                job_description=job_description,
            )
        except Exception:
            pass

    return generate_deterministic_critique(
        resume_text=resume_text,
        job_description=job_description,
    )


def generate_deterministic_critique(
    resume_text: str,
    job_description: str,
) -> CritiqueResult:
    """Analyze actual resume bullets & skill gaps without external LLM calls."""
    sections, _, missing_sections = segment_sections(resume_text)
    bullets = extract_bullets(sections, resume_text)
    impact = evaluate_bullet_impact(bullets, resume_text)

    weak_suggestions: list[ActionVerbSuggestion] = []
    unquantified_examples: list[str] = []

    for bullet in bullets:
        lowered = bullet.lower()
        for phrase in WEAK_ACTION_PHRASES:
            if phrase in lowered:
                replacement = WEAK_VERB_REPLACEMENTS.get(phrase, "Architected / Delivered")
                weak_suggestions.append(
                    ActionVerbSuggestion(
                        original=bullet[:120],
                        suggestion=f"เปลี่ยน '{phrase}' เป็นคำกริยาเชิงรุก เช่น {replacement}",
                    )
                )
                break
        if not METRIC_RE.search(bullet) and len(unquantified_examples) < 2:
            unquantified_examples.append(bullet[:90])

    quantification_tips: list[str] = []
    if not bullets:
        quantification_tips.append(
            "ในส่วนประสบการณ์หรือโปรเจกต์ แนะนำให้เขียนเป็นข้อย่อย (Bullet points) แบบกระชับพร้อมตัวเลขวัดผล เช่น "
            "\"พัฒนาหน้าเว็บด้วย React และปรับปรุงความเร็วการโหลดหน้าเพจลง 35%\" เพื่อช่วยให้ HR เห็นภาพผลงานชัดเจนขึ้น"
        )
    elif impact.quantified_count == 0:
        quantification_tips.append(
            "ยังไม่พบตัวเลขชี้วัดผลลัพธ์ในข้อย่อย ลองเติมข้อมูลเชิงปริมาณ เช่น เปอร์เซ็นต์ที่เร็วขึ้น, จำนวนผู้ใช้งาน, หรือระยะเวลาที่ลดลง (สูตร Google XYZ: ทำอะไร + ได้ผลเท่าไร + ด้วยวิธีไหน)"
        )
    for ex in unquantified_examples:
        quantification_tips.append(
            f"ในข้อ \"{ex}...\" ลองระบุผลลัพธ์ที่เป็นตัวเลขเพิ่มเติม (เช่น รองรับผู้ใช้กี่คน หรือลดขั้นตอนงานได้กี่เปอร์เซ็นต์)"
        )

    strengths: list[str] = []
    weaknesses: list[str] = []

    if impact.quantified_count > 0:
        strengths.append(
            f"มีการระบุผลลัพธ์เชิงตัวเลขชัดเจน ({impact.quantified_count} หัวข้อ) ช่วยให้ HR เห็นความคุ้มค่าได้เร็ว"
        )
    if impact.strong_verb_count >= 2:
        strengths.append(
            f"ขึ้นต้นประโยคด้วย Action Verbs ที่ทรงพลัง ({impact.strong_verb_count} หัวข้อ)"
        )
    if not missing_sections:
        strengths.append("โครงสร้างหัวข้อมาตรฐานครบถ้วน (Experience, Education, Skills)")

    if job_description.strip():
        gap = compute_ats_match(resume_text, job_description)
        if gap.matched_hard_skills:
            strengths.append(
                f"ทักษะเทคนิคตรงตามเกณฑ์ {len(gap.matched_hard_skills)} รายการ: {', '.join(gap.matched_hard_skills[:6])}"
            )
        if gap.missing_hard_skills:
            weaknesses.append(
                f"ยังขาด Hard Skills สำคัญตามเกณฑ์: {', '.join(gap.missing_hard_skills[:6])}"
            )
        if gap.missing_soft_skills:
            weaknesses.append(
                f"ยังไม่พบคีย์เวิร์ดด้าน Soft Skills: {', '.join(gap.missing_soft_skills[:4])}"
            )

    if weak_suggestions:
        weaknesses.append(
            f"พบ {len(weak_suggestions)} ประโยคที่ใช้คำกริยาเชิงรับ (เช่น 'Responsible for' / 'รับผิดชอบ')"
        )
    if missing_sections:
        weaknesses.append(f"ไม่พบหัวข้อมาตรฐาน: {', '.join(missing_sections)}")
    if not strengths:
        strengths.append("เอกสารมีเนื้อหาพร้อมสำหรับการวิเคราะห์เบื้องต้น")
    if not weaknesses:
        weaknesses.append("ภาพรวมดีมาก สามารถปรับเพิ่มคีย์เวิร์ดเฉพาะทางของแต่ละบริษัทเพิ่มเติมได้")

    return CritiqueResult(
        weak_action_verbs=weak_suggestions[:5],
        quantification_tips=quantification_tips[:4],
        hr_strengths=strengths[:4],
        hr_weaknesses=weaknesses[:4],
    )


async def _call_gemini(
    api_key: str,
    model: str,
    resume_text: str,
    job_description: str,
) -> CritiqueResult:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    prompt = (
        f"{_CRITIQUE_SYSTEM_PROMPT}\n\n"
        f"Job Description / Criteria:\n{job_description[:4000]}\n\n"
        f"Resume:\n{resume_text[:8000]}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()
    raw_json = data["candidates"][0]["content"]["parts"][0]["text"]
    return CritiqueResult.model_validate(_parse_json_object(raw_json))


async def _call_openai(
    api_key: str,
    model: str,
    resume_text: str,
    job_description: str,
) -> CritiqueResult:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": _CRITIQUE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Job Description / Criteria:\n{job_description[:4000]}\n\n"
                    f"Resume:\n{resume_text[:8000]}"
                ),
            },
        ],
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
    raw_json = data["choices"][0]["message"]["content"]
    return CritiqueResult.model_validate(_parse_json_object(raw_json))


def _parse_json_object(raw: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    return json.loads(cleaned)

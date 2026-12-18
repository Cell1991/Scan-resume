"""MongoDB-backed company job catalog + ultra-fast (<15ms) matcher.

Design goals:
- 100% READ-ONLY toward UAT (never writes, edits, or deletes upstream jobs).
- Single Source of Truth in shared MongoDB (`job_criteria`, `catalog_meta`),
  eliminating duplicate SQLite storage and cross-service mirror syncs.
- Short-TTL in-memory cache so listing criteria and recommending top jobs run in < 15ms.
- Preserves HR's local customizations (`isCustom=True`) across catalog re-syncs.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import re
import time
from typing import Any

from pymongo import ASCENDING, DESCENDING, UpdateOne

from app.core.database import get_db
from app.services.scoring.ats_scorer import (
    HARD_SKILL_ALIASES,
    SOFT_SKILL_ALIASES,
    _count_alias_occurrences,
    extract_all_resume_skills,
)

_CATEGORY_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "ไอทีและพัฒนาซอฟต์แวร์",
        re.compile(
            r"developer|software\s*(?:eng|dev|test|arch)|programmer|front[\s\-]?end|back[\s\-]?end|full[\s\-]?stack|"
            r"\bit\b|it\s*support|itsupport|helpdesk|cyber|network\s*eng|system\s*eng|system\s*admin|sysadmin|"
            r"data\s*(?:analy|scien|eng)|business\s*intelligence|\bqa\b|\btester\b|system\s*analy|business\s*analy|"
            r"devops|cloud\s*eng|erp|sap\s*(?:consult|abap|basis)|โปรแกรมเมอร์|ไอที|คอมพิวเตอร์|ดูแลระบบ|ซอฟต์แวร์|พัฒนาเว็บ",
            re.IGNORECASE,
        ),
    ),
    (
        "ออกแบบและสร้างสรรค์",
        re.compile(
            r"\bux\b|\bui\b|ui/ux|ux/ui|graphic|กราฟิก|กราฟฟิก|ดีไซน์|creative|video|วิดีโอ|ตัดต่อ|"
            r"photogr|ช่างภาพ|art\s*director|motion|illustrat|designer",
            re.IGNORECASE,
        ),
    ),
    (
        "การแพทย์และสุขภาพ",
        re.compile(
            r"แพทย์|พยาบาล|เภสัช|nurse|doctor|pharmac|คลินิก|clinic|โรงพยาบาล|hospital|"
            r"ทันต|dental|กายภาพ|therap|health|สุขภาพ|โภชน|เทคนิคการแพทย์|แพ็คยา|\bivf\b|ความงาม|beauty|สปา",
            re.IGNORECASE,
        ),
    ),
    (
        "การตลาดและคอนเทนต์",
        re.compile(
            r"marketing|การตลาด|\bseo\b|\bsem\b|content|brand|digital\s*market|social\s*media|"
            r"live\s*strem|live\s*stream|ไลฟ์|ประชาสัมพันธ์|\bpr\b|event|อีเวนต์|market\s*research|analytics\s*strategist",
            re.IGNORECASE,
        ),
    ),
    (
        "งานขายและพัฒนาธุรกิจ",
        re.compile(
            r"sale|ขาย|account\s*exec|business\s*dev|พัฒนาธุรกิจ|\bbd\b|presale|\bpc\b|telesale|"
            r"จัดซื้อ|purchas|procur|merchandis|export|import|ระหว่างประเทศ|ลูกค้าสัมพันธ์|\bcrm\b|ตัวแทน",
            re.IGNORECASE,
        ),
    ),
    (
        "บัญชีและการเงิน",
        re.compile(
            r"account|บัญชี|finance|financial|การเงิน|สินเชื่อ|audit|ตรวจสอบบัญชี|ภาษี|\btax\b|"
            r"payroll|credit|treasury|ลงทุน|bank|ธนาคาร|แคชเชียร์",
            re.IGNORECASE,
        ),
    ),
    (
        "บริการลูกค้าและ Call Center",
        re.compile(
            r"call\s*center|customer\s*service|customer\s*support|บริการลูกค้า|รับสาย|ต้อนรับ|"
            r"reception|front\s*office|concierge|hospitality|โรงแรม|restaurant|ร้านอาหาร|บาริสต้า|service\s*staff",
            re.IGNORECASE,
        ),
    ),
    (
        "วิศวกรรม ช่าง และผลิต",
        re.compile(
            r"engineer|วิศวกร|วิศกร|ช่าง|technician|foreman|โฟร์แมน|draftman|maintenance|ซ่อมบำรุง|"
            r"ผลิต|production|factory|โรงงาน|\bqc\b|safety|จป\.|คลังสินค้า|warehouse|logistic|จัดส่ง|ขนส่ง|"
            r"ขับรถ|driver|supply\s*chain|ไฟฟ้า|เครื่องกล|โยธา|ก่อสร้าง|สถาปนิก|architect|\bcad\b|autocad|survey",
            re.IGNORECASE,
        ),
    ),
    (
        "บริหาร ธุรการ และ HR",
        re.compile(
            r"admin|ธุรการ|ประสานงาน|coordinator|clerk|เลขา|secretary|personal\s*assistant|"
            r"\bhr\b|human\s*resource|recruit|บุคคล|สรรหา|ฝึกอบรม|training|office|สำนักงาน|เอกสาร|document|"
            r"legal|กฎหมาย|compliance|ล่าม|interpreter|translator|แปลภาษา|project\s*manager|project\s*impl|"
            r"assistant\s*manager|ผู้จัดการ|operation|ปฏิบัติการ",
            re.IGNORECASE,
        ),
    ),
]

_QA_JUNK_TITLE_RE = re.compile(
    r"^(?:test|ทดสอบ|เทส|dummy|sample)\b|^test[\u0e00-\u0e7f]|ทดสอบ\s*ai|เทสบัก",
    re.IGNORECASE,
)
_THAI_MASH_RE = re.compile(r"^[ก-ฮ]{3,8}$")


def is_junk_job_record(job_id: str, position: str) -> bool:
    """Filter out QA test entries and keyboard-mash dummy records from UAT."""
    jid = (job_id or "").strip().lower()
    pos = re.sub(r"\s+", " ", (position or "")).strip()
    if not pos or len(pos) < 2:
        return True
    if jid.startswith("test"):
        return True
    if _QA_JUNK_TITLE_RE.search(pos):
        return True
    if _THAI_MASH_RE.match(pos) and pos not in ("ผจก", "จป"):
        return True
    if pos.lower() in ("test", "backend", "frontend") and not jid.isdigit():
        return True
    return False


def classify_job_category(job_title: str) -> str:
    """Classify a job title into one of the clean Thai HR job function categories."""
    cleaned = (job_title or "").strip()
    for cat_name, pattern in _CATEGORY_RULES:
        if pattern.search(cleaned):
            return cat_name
    return "อื่นๆ"


def resume_text_hash(resume_text: str) -> str:
    normalized = re.sub(r"\s+", " ", (resume_text or "")).strip().lower()[:12_000]
    return hashlib.sha256(normalized.encode("utf-8", errors="ignore")).hexdigest()

# Domain templates used strictly to bootstrap editable starter skills for each real UAT position
# based on its real title + UAT scoring categories (so HR gets useful criteria immediately
# instead of blank skill lists, and can customize any position locally).
_ROLE_SKILL_TEMPLATES: list[tuple[re.Pattern[str], list[str], list[str], list[str], float]] = [
    (
        re.compile(r"full[\s\-]?stack", re.IGNORECASE),
        ["TypeScript", "React", "Node.js", "SQL", "REST API", "Git", "Docker", "PostgreSQL"],
        ["TypeScript", "React", "Node.js", "SQL"],
        ["Problem Solving", "Teamwork", "Communication"],
        2.0,
    ),
    (
        re.compile(r"back[\s\-]?end", re.IGNORECASE),
        ["Python", "SQL", "REST API", "Node.js", "PostgreSQL", "Docker", "Git", "FastAPI"],
        ["SQL", "REST API", "Git", "Docker"],
        ["Problem Solving", "Teamwork", "Communication"],
        1.0,
    ),
    (
        re.compile(r"\bmobile\b|\bflutter\b|\bios\b|\bandroid\b|react\s*native", re.IGNORECASE),
        ["Flutter", "React Native", "REST API", "Git", "TypeScript", "Firebase"],
        ["REST API", "Git", "TypeScript"],
        ["Problem Solving", "Teamwork", "Communication"],
        1.0,
    ),
    (
        re.compile(r"front[\s\-]?end|ui\s*developer|web\s*developer", re.IGNORECASE),
        ["React", "TypeScript", "JavaScript", "HTML/CSS", "Next.js", "Tailwind CSS", "REST API", "Git"],
        ["React", "TypeScript", "JavaScript", "HTML/CSS"],
        ["Teamwork", "Communication", "Problem Solving"],
        1.0,
    ),
    (
        re.compile(r"data\s*engineer|etl|big\s*data|warehouse", re.IGNORECASE),
        ["Python", "SQL", "PostgreSQL", "Docker", "AWS", "Data Analysis", "Git"],
        ["Python", "SQL", "Data Analysis"],
        ["Analytical Thinking", "Problem Solving", "Communication"],
        1.0,
    ),
    (
        re.compile(r"data\s*analy|data\s*scien|business\s*intelligence|\bbi\b", re.IGNORECASE),
        ["SQL", "Python", "Excel", "Power BI", "Tableau", "Data Analysis"],
        ["SQL", "Excel", "Data Analysis"],
        ["Analytical Thinking", "Communication", "Presentation"],
        1.0,
    ),
    (
        re.compile(r"tester|\bqa\b|quality\s*assurance|automate\s*test", re.IGNORECASE),
        ["Automated Testing", "Manual Testing", "SQL", "REST API", "Git", "Agile / Scrum"],
        ["Manual Testing", "SQL", "REST API"],
        ["Analytical Thinking", "Problem Solving", "Communication"],
        1.0,
    ),
    (
        re.compile(r"devops|cloud|sre|infrastructure", re.IGNORECASE),
        ["Docker", "Kubernetes", "Linux", "AWS", "CI/CD", "Git", "Python"],
        ["Docker", "Linux", "CI/CD"],
        ["Problem Solving", "Teamwork", "Communication"],
        2.0,
    ),
    (
        re.compile(r"network|cyber\s*security|security\s*engineer", re.IGNORECASE),
        ["Network Security", "Linux", "TCP/IP", "Firewall", "Cloud", "Troubleshooting"],
        ["Network Security", "Linux"],
        ["Problem Solving", "Communication", "Teamwork"],
        1.0,
    ),
    (
        re.compile(r"system\s*engineer|system\s*admin|sysadmin", re.IGNORECASE),
        ["Linux", "Windows Server", "Network Security", "Docker", "Cloud", "SQL"],
        ["Linux", "Network Security"],
        ["Problem Solving", "Teamwork", "Communication"],
        1.0,
    ),
    (
        re.compile(r"it\s*support|helpdesk|technical\s*support|ดูแลระบบคอมพิวเตอร์|เทคนิคคอมพิวเตอร์", re.IGNORECASE),
        ["Windows", "Hardware", "Network", "Troubleshooting", "Helpdesk", "Microsoft Office"],
        ["Troubleshooting", "Network"],
        ["Communication", "Problem Solving", "Service Mind"],
        0.0,
    ),
    (
        re.compile(r"software\s*(?:engineer|developer)|programmer|\bdeveloper\b|โปรแกรมเมอร์|วิศวกรซอฟต์แวร์", re.IGNORECASE),
        ["Java", "Python", "JavaScript", "SQL", "REST API", "Git", "Docker"],
        ["SQL", "Git", "REST API"],
        ["Problem Solving", "Teamwork", "Communication"],
        1.0,
    ),
    (
        re.compile(r"system\s*analyst|business\s*analyst|\bsa\b|\bba\b|product\s*owner", re.IGNORECASE),
        ["SQL", "System Analysis", "Requirement Gathering", "UML", "Excel", "Agile / Scrum"],
        ["Requirement Gathering", "SQL"],
        ["Analytical Thinking", "Communication", "Presentation"],
        2.0,
    ),
    (
        re.compile(r"\bux\b|\bui\b|\bui/ux\b|\bux/ui\b|design|graphic|ดีไซน์|กราฟิก", re.IGNORECASE),
        ["Figma", "UI/UX Design", "Adobe Photoshop", "Adobe Illustrator", "Prototyping"],
        ["Figma", "UI/UX Design"],
        ["Communication", "Teamwork", "Creativity"],
        1.0,
    ),
    (
        re.compile(r"marketing|การตลาด|digital\s*market|seo|content|brand", re.IGNORECASE),
        ["Digital Marketing", "Facebook Ads", "Google Ads", "SEO", "Content Marketing", "Google Analytics", "Excel"],
        ["Digital Marketing", "Content Marketing"],
        ["Communication", "Creativity", "Analytical Thinking"],
        1.0,
    ),
    (
        re.compile(r"sale|ขาย|account\s*executive|business\s*development|presale", re.IGNORECASE),
        ["Sales", "B2B Sales", "Negotiation", "CRM", "Presentation", "Excel"],
        ["Sales", "Negotiation"],
        ["Communication", "Negotiation", "Presentation"],
        1.0,
    ),
    (
        re.compile(r"account|finance|บัญชี|การเงิน|สินเชื่อ|audit", re.IGNORECASE),
        ["Accounting", "Financial Analysis", "Excel", "Taxation", "ERP", "SAP"],
        ["Accounting", "Excel"],
        ["Analytical Thinking", "Time Management", "Communication"],
        1.0,
    ),
    (
        re.compile(r"\bhr\b|human\s*resource|recruit|บุคคล|สรรหา", re.IGNORECASE),
        ["Recruitment", "HR Operations", "Payroll", "Labor Law", "Excel", "Communication"],
        ["Recruitment", "Communication"],
        ["Communication", "Negotiation", "Teamwork"],
        1.0,
    ),
    (
        re.compile(r"admin|ธุรการ|ประสานงาน|coordinator|clerk|เลขา", re.IGNORECASE),
        ["Microsoft Office", "Excel", "Document Control", "Coordination"],
        ["Microsoft Office", "Excel"],
        ["Communication", "Time Management", "Teamwork"],
        0.0,
    ),
    (
        re.compile(r"ช่าง|technician|engineer|วิศวกร|maintenance|ซ่อมบำรุง", re.IGNORECASE),
        ["Maintenance", "Troubleshooting", "Technical Support", "Safety"],
        ["Maintenance", "Troubleshooting"],
        ["Problem Solving", "Teamwork", "Communication"],
        1.0,
    ),
]

_FRESH_GRAD_RE = re.compile(r"จบใหม่|ฝึกงาน|intern|trainee|fresh|entry|junior", re.IGNORECASE)
_SENIOR_RE = re.compile(r"\bsenior\b|\blead\b|manager|ผู้จัดการ|หัวหน้า|director|avp|vp", re.IGNORECASE)
_MID_RE = re.compile(r"mid[\s\-]?level|supervisor|sup\.|specialist", re.IGNORECASE)

# Explicit technology mentions inside a job title (e.g. "Software Engineer (Java, .net)")
_TITLE_SKILL_EXTRACT_RE = re.compile(
    r"\b(java|\.net|c#|c\+\+|python|react|angular|vue|node\.?js|php|laravel|go|golang|rust|kotlin|swift|flutter|sap|erp|aws|azure|gcp|sql|oracle|power\s*bi|tableau|figma|seo|crm|hris)\b",
    re.IGNORECASE,
)

_CANON_MAP = {k.lower(): k for k in HARD_SKILL_ALIASES}


def _infer_profile_from_uat_job(position: str, categories: list[str]) -> tuple[list[str], list[str], list[str], float]:
    """Generate clean, realistic starter criteria from a real UAT job title & categories."""
    hard: list[str] = []
    must: list[str] = []
    soft: list[str] = ["Communication", "Teamwork", "Problem Solving"]
    min_exp = 1.0

    # 1. Extract explicit skills mentioned directly inside the real job title (e.g. "(Java, .net)")
    for m in _TITLE_SKILL_EXTRACT_RE.finditer(position):
        raw = m.group(1).strip()
        canon = _CANON_MAP.get(raw.lower(), raw.upper() if len(raw) <= 3 else raw.title())
        if canon.lower() == ".net":
            canon = ".NET"
        if not any(s.lower() == canon.lower() for s in hard):
            hard.append(canon)
        if not any(s.lower() == canon.lower() for s in must):
            must.append(canon)

    # 2. Match domain template
    matched_template = False
    for pat, t_hard, t_must, t_soft, t_exp in _ROLE_SKILL_TEMPLATES:
        if pat.search(position):
            matched_template = True
            for s in t_hard:
                if not any(x.lower() == s.lower() for x in hard):
                    hard.append(s)
            for s in t_must:
                if not any(x.lower() == s.lower() for x in must):
                    must.append(s)
            soft = list(t_soft)
            min_exp = t_exp
            break

    if not matched_template:
        # Infer from UAT categories if title is generic Thai
        cats_joined = " ".join(categories).lower()
        if "programming" in cats_joined or "software" in cats_joined:
            hard.extend(["Python", "JavaScript", "SQL", "Git"])
            must.extend(["SQL", "Git"])
        elif "infrastructure" in cats_joined:
            hard.extend(["Linux", "Network Security", "Troubleshooting"])
            must.extend(["Linux", "Network Security"])
        elif not hard:
            hard.extend(["Microsoft Office", "Excel"])
            must.extend(["Excel"])

    # 3. Adjust minimum experience from real title cues
    if _FRESH_GRAD_RE.search(position):
        min_exp = 0.0
    elif _SENIOR_RE.search(position):
        min_exp = max(min_exp, 3.0)
    elif _MID_RE.search(position):
        min_exp = max(min_exp, 2.0)

    return hard[:10], must[:5], soft[:5], min_exp


# Short-TTL in-memory read cache (30s) so Gateway writes appear promptly while keeping
# recommend_jobs sub-5ms without querying MongoDB on every request.
_CACHE_TTL_SECONDS = 30.0
_PROFILES_CACHE: dict[int, tuple[float, list[dict[str, Any]]]] = {}


def _invalidate_cache(_unused: Any = None) -> None:
    _PROFILES_CACHE.clear()


def _doc_to_profile(doc: dict[str, Any]) -> dict[str, Any]:
    title = str(doc.get("jobTitle") or "")
    cat = str(doc.get("category") or "").strip() or classify_job_category(title)
    return {
        "id": str(doc.get("profileId") or ""),
        "uatJobId": str(doc.get("uatJobId") or ""),
        "jobTitle": title,
        "category": cat,
        "hardSkills": list(doc.get("hardSkills") or []),
        "mustHaveSkills": list(doc.get("mustHaveSkills") or []),
        "softSkills": list(doc.get("softSkills") or []),
        "minExperienceYears": float(doc.get("minExperienceYears") or 0.0),
        "categories": list(doc.get("categories") or []),
        "source": str(doc.get("source") or "custom"),
        "isCustom": bool(doc.get("isCustom", False)),
    }


def get_catalog_stats(_unused: Any = None) -> dict[str, Any]:
    db = get_db()
    count = db["job_criteria"].count_documents({})
    meta = db["catalog_meta"].find_one({"key": "main"}) or {}
    return {
        "count": int(count),
        "last_synced_at": meta.get("last_synced_at"),
        "uat_raw_total": int(meta.get("uat_raw_total") or 0),
    }


def is_catalog_stale(max_age_hours: float = 6.0, _unused: Any = None) -> bool:
    stats = get_catalog_stats()
    if stats["count"] == 0 or not stats["last_synced_at"]:
        return True
    try:
        synced_dt = datetime.fromisoformat(str(stats["last_synced_at"]))
        if synced_dt.tzinfo is None:
            synced_dt = synced_dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - synced_dt) >= timedelta(hours=max_age_hours)
    except ValueError:
        return True


def upsert_uat_jobs_snapshot(
    uat_jobs: list[dict[str, Any]],
    db_path: Any = None,
) -> dict[str, Any]:
    """Deduplicate real UAT jobs by normalized position title and save to MongoDB.

    Filters out QA test / junk records and preserves any HR-customized rows (`isCustom=True`).
    """
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()
    by_title: dict[str, dict[str, Any]] = {}
    for job in uat_jobs:
        jid = str(job.get("job_id") or "").strip()
        pos = re.sub(r"\s+", " ", str(job.get("position") or "")).strip()
        if is_junk_job_record(jid, pos):
            continue
        key = pos.lower()
        existing = by_title.get(key)
        if existing is None or len(job.get("categories") or []) > len(existing.get("categories") or []):
            by_title[key] = {**job, "job_id": jid, "position": pos}

    db = get_db()
    col = db["job_criteria"]

    # Remove any previously stored non-custom junk rows cleanly
    junk_ids = [
        d["profileId"]
        for d in col.find({"isCustom": {"$ne": True}}, {"profileId": 1, "uatJobId": 1, "jobTitle": 1})
        if is_junk_job_record(str(d.get("uatJobId") or ""), str(d.get("jobTitle") or ""))
    ]
    if junk_ids:
        col.delete_many({"profileId": {"$in": junk_ids}, "isCustom": {"$ne": True}})

    custom_ids = {
        d["profileId"]
        for d in col.find({"isCustom": True}, {"profileId": 1})
    }

    ops: list[UpdateOne] = []
    inserted_or_updated = 0
    for job in by_title.values():
        pid = f"uat-{job['job_id']}"
        if pid in custom_ids:
            continue
        hard, must, soft, min_exp = _infer_profile_from_uat_job(
            job["position"], job.get("categories") or []
        )
        cat = classify_job_category(job["position"])
        ops.append(
            UpdateOne(
                {"profileId": pid, "isCustom": {"$ne": True}},
                {
                    "$set": {
                        "profileId": pid,
                        "uatJobId": str(job["job_id"]),
                        "jobTitle": job["position"],
                        "category": cat,
                        "hardSkills": hard,
                        "mustHaveSkills": must,
                        "softSkills": soft,
                        "minExperienceYears": float(min_exp),
                        "categories": list(job.get("categories") or []),
                        "source": "uat",
                        "isCustom": False,
                        "updated_at": now_dt,
                    },
                    "$setOnInsert": {
                        "maxSalaryBudget": 0,
                        "minToeicScore": 0,
                        "created_at": now_dt,
                    },
                },
                upsert=True,
            )
        )
        inserted_or_updated += 1

    if ops:
        try:
            col.bulk_write(ops, ordered=False)
        except TypeError:
            # Fallback for mongomock < 4.3 whose BulkOperationBuilder rejects pymongo 4.10's `sort` kwarg
            for op in ops:
                col.update_one(op._filter, op._doc, upsert=bool(op._upsert))

    db["catalog_meta"].update_one(
        {"key": "main"},
        {
            "$set": {
                "last_synced_at": now,
                "uat_raw_total": len(uat_jobs),
                "updatedAt": now_dt,
            },
            "$setOnInsert": {"createdAt": now_dt},
        },
        upsert=True,
    )
    total_now = col.count_documents({})
    _invalidate_cache()
    return {
        "synced_unique_jobs": inserted_or_updated,
        "total_catalog_jobs": int(total_now),
        "uat_raw_total": len(uat_jobs),
        "last_synced_at": now,
    }


def list_company_profiles(
    q: str = "",
    limit: int = 1000,
    db_path: Any = None,
) -> list[dict[str, Any]]:
    db = get_db()
    cache_key = id(db)
    cached = _PROFILES_CACHE.get(cache_key)
    now_mono = time.monotonic()
    if cached is not None and (now_mono - cached[0]) < _CACHE_TTL_SECONDS:
        all_profiles = cached[1]
    else:
        docs = list(
            db["job_criteria"]
            .find({})
            .sort([("isCustom", DESCENDING), ("jobTitle", ASCENDING)])
        )
        docs.sort(key=lambda d: (0 if d.get("isCustom") else 1, str(d.get("jobTitle") or "").lower()))
        all_profiles = [_doc_to_profile(d) for d in docs]
        _PROFILES_CACHE[cache_key] = (now_mono, all_profiles)

    if q.strip():
        needle = q.strip().lower()
        filtered = [
            p
            for p in all_profiles
            if needle in p["jobTitle"].lower()
            or needle in p["category"].lower()
            or any(needle in s.lower() for s in p["hardSkills"])
        ]
        return filtered[:limit]
    return all_profiles[:limit]


def save_company_profile(
    profile_id: str,
    *,
    job_title: str,
    hard_skills: list[str],
    must_have_skills: list[str],
    soft_skills: list[str],
    min_experience_years: float,
    category: str = "",
    db_path: Any = None,
) -> dict[str, Any]:
    now_dt = datetime.now(timezone.utc)
    clean_title = job_title.strip()
    resolved_cat = category.strip() or classify_job_category(clean_title)
    db = get_db()
    col = db["job_criteria"]
    existing = col.find_one({"profileId": profile_id}) or {}
    col.update_one(
        {"profileId": profile_id},
        {
            "$set": {
                "profileId": profile_id,
                "uatJobId": str(existing.get("uatJobId") or ""),
                "jobTitle": clean_title,
                "category": resolved_cat,
                "hardSkills": list(hard_skills),
                "mustHaveSkills": list(must_have_skills),
                "softSkills": list(soft_skills),
                "minExperienceYears": max(0.0, float(min_experience_years or 0.0)),
                "categories": list(existing.get("categories") or []),
                "source": str(existing.get("source") or "custom"),
                "isCustom": True,
                "updated_at": now_dt,
            },
            "$setOnInsert": {
                "maxSalaryBudget": 0,
                "minToeicScore": 0,
                "created_at": now_dt,
            },
        },
        upsert=True,
    )
    saved = col.find_one({"profileId": profile_id}) or {}
    _invalidate_cache()
    return _doc_to_profile(saved)


def get_cached_uat_recommendations(
    resume_hash: str,
    *,
    limit: int = 4,
    exclude_title: str = "",
    ttl_hours: float = 24.0,
    db_path: Any = None,
) -> tuple[list[dict[str, Any]], int] | None:
    """Return fresh cached UAT AI recommendations in < 5ms, filtered cleanly by exclude_title."""
    db = get_db()
    doc = db["uat_recommend_cache"].find_one({"resume_hash": resume_hash})
    if doc is None:
        return None
    try:
        created = datetime.fromisoformat(str(doc.get("created_at") or ""))
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - created) > timedelta(hours=ttl_hours):
            return None
        raw_items = doc.get("items") or []
    except (ValueError, TypeError):
        return None
    if not isinstance(raw_items, list) or not raw_items:
        return None

    exclude_base = _title_base_key(exclude_title) if exclude_title.strip() else ""
    picked: list[dict[str, Any]] = []
    seen_bases: set[str] = set()
    for it in raw_items:
        pos = str(it.get("position") or "").strip()
        if not pos:
            continue
        base = _title_base_key(pos)
        if exclude_base and base == exclude_base:
            continue
        if base in seen_bases:
            continue
        seen_bases.add(base)
        picked.append(it)
        if len(picked) >= limit:
            break
    return picked, int(doc.get("total_catalog_jobs") or 0)


def save_cached_uat_recommendations(
    resume_hash: str,
    uat_items: list[dict[str, Any]],
    total_catalog_jobs: int,
    db_path: Any = None,
) -> list[dict[str, Any]]:
    """Clean, deduplicate, and map live UAT AI scores to catalog IDs, caching BOTH
    the top recommendation list AND all per-job scores in MongoDB.
    """
    profiles = list_company_profiles(limit=2000)
    by_uat_id = {p["uatJobId"]: p for p in profiles if p.get("uatJobId")}
    by_title_low = {p["jobTitle"].strip().lower(): p for p in profiles}

    top_cleaned: list[dict[str, Any]] = []
    seen_top_bases: set[str] = set()
    per_job_rows: dict[str, dict[str, Any]] = {}

    for row in uat_items:
        raw_jid = str(row.get("job_id") or "").strip()
        pos = re.sub(r"\s+", " ", str(row.get("position") or "")).strip()
        if is_junk_job_record(raw_jid, pos):
            continue
        score = round(min(100.0, max(0.0, float(row.get("final_score") or 0.0))), 1)
        raw_details = row.get("score_details")
        score_details = (
            {
                str(k): float(v)
                for k, v in raw_details.items()
                if isinstance(v, (int, float))
            }
            if isinstance(raw_details, dict)
            else {}
        )

        matched_prof = by_uat_id.get(raw_jid) or by_title_low.get(pos.lower())
        canonical_id = matched_prof["id"] if matched_prof else f"uat-{raw_jid}"
        canonical_title = matched_prof["jobTitle"] if matched_prof else pos
        cat = matched_prof["category"] if matched_prof else classify_job_category(canonical_title)

        entry = {
            "job_id": canonical_id,
            "position": canonical_title,
            "final_score": score,
            "total_score": float(row.get("total_score") or 0.0),
            "full_score": float(row.get("full_score") or 10.0),
            "score_details": score_details,
            "matched_preview": cat,
            "must_summary": "คะแนนจาก AI บริษัท",
        }

        existing = per_job_rows.get(canonical_id)
        if existing is None or score > existing["final_score"]:
            per_job_rows[canonical_id] = entry

        if score > 0 and len(top_cleaned) < 12:
            base = _title_base_key(canonical_title)
            if base not in seen_top_bases:
                seen_top_bases.add(base)
                top_cleaned.append(entry)

    if not per_job_rows:
        return []

    now = datetime.now(timezone.utc).isoformat()
    db = get_db()
    if top_cleaned:
        db["uat_recommend_cache"].update_one(
            {"resume_hash": resume_hash},
            {
                "$set": {
                    "resume_hash": resume_hash,
                    "items": top_cleaned,
                    "total_catalog_jobs": int(total_catalog_jobs or len(profiles)),
                    "created_at": now,
                }
            },
            upsert=True,
        )
    db["uat_resume_job_scores"].delete_many({"resume_hash": resume_hash})
    db["uat_resume_job_scores"].insert_many(
        [
            {
                "resume_hash": resume_hash,
                "job_id": it["job_id"],
                "position": it["position"],
                "position_norm": re.sub(r"\s+", " ", it["position"]).strip().lower(),
                "final_score": it["final_score"],
                "total_score": it["total_score"],
                "full_score": it["full_score"],
                "score_details": it["score_details"],
                "created_at": now,
            }
            for it in per_job_rows.values()
        ]
    )
    return top_cleaned


def delete_company_profile(profile_id: str, db_path: Any = None) -> bool:
    res = get_db()["job_criteria"].delete_one({"profileId": profile_id})
    deleted = res.deleted_count > 0
    if deleted:
        _invalidate_cache()
    return deleted


# --- Ultra-fast (< 10ms) Local Recommender Across All Synced Real Company Jobs ---

_TOKEN_RE = re.compile(r"[a-zA-Z0-9#+.]{2,}|[\u0e00-\u0e7f]{2,}")

_ROLE_FAMILY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("fullstack", re.compile(r"full[\s\-]?stack", re.IGNORECASE)),
    ("frontend", re.compile(r"front[\s\-]?end|ui\s*developer", re.IGNORECASE)),
    ("backend", re.compile(r"back[\s\-]?end", re.IGNORECASE)),
    ("mobile", re.compile(r"\bmobile\b|\bflutter\b|\bios\b|\bandroid\b|react\s*native", re.IGNORECASE)),
    ("devops", re.compile(r"devops|cloud|sre", re.IGNORECASE)),
    ("data_engineer", re.compile(r"data\s*engineer|etl|big\s*data", re.IGNORECASE)),
    ("data_analyst", re.compile(r"data\s*analy|data\s*scien|business\s*intelligence|\bbi\b", re.IGNORECASE)),
    ("qa", re.compile(r"tester|\bqa\b|quality\s*assurance", re.IGNORECASE)),
    ("network", re.compile(r"network|cyber\s*security|security\s*engineer", re.IGNORECASE)),
    ("system_engineer", re.compile(r"system\s*engineer|system\s*admin|sysadmin", re.IGNORECASE)),
    ("it_support", re.compile(r"it\s*support|helpdesk|technical\s*support", re.IGNORECASE)),
    ("ba_sa", re.compile(r"system\s*analyst|business\s*analyst|\bsa\b|\bba\b|product\s*owner", re.IGNORECASE)),
    ("software", re.compile(r"software\s*(?:engineer|developer)|programmer|web\s*developer", re.IGNORECASE)),
]


def _title_base_key(title: str) -> str:
    """Normalize role variants into a family key so top-4 recommendations stay genuinely diverse."""
    for family, pat in _ROLE_FAMILY_PATTERNS:
        if pat.search(title):
            return family
    cleaned = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", title)
    cleaned = re.split(r"[/|·]|\s+[-–—]\s+|ประจำ|สาขา|เขต", cleaned)[0]
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned or title.strip().lower()


def recommend_jobs_local_fast(
    resume_text: str,
    limit: int = 4,
    exclude_title: str = "",
    db_path: Path | None = None,
    exp_years: float | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Score a resume against all 550+ real synced company jobs locally in < 15ms.

    Returns clean, diverse, deduplicated top matching company jobs with readable Thai reasons.
    """
    profiles = list_company_profiles(limit=1000, db_path=db_path)
    if not profiles:
        return [], 0

    text_lower = resume_text.lower()
    resume_skills = {s.lower() for s in extract_all_resume_skills(resume_text)}
    resume_tokens = set(_TOKEN_RE.findall(text_lower))
    exclude_base = _title_base_key(exclude_title) if exclude_title.strip() else ""

    # Memoize boundary-safe skill checks across all 550+ jobs so each unique skill is tested once
    skill_hit_cache: dict[str, bool] = {}

    def _has_skill(sk: str) -> bool:
        sk_low = sk.lower()
        cached = skill_hit_cache.get(sk_low)
        if cached is not None:
            return cached
        if sk_low in resume_skills:
            skill_hit_cache[sk_low] = True
            return True
        aliases = HARD_SKILL_ALIASES.get(sk) or SOFT_SKILL_ALIASES.get(sk) or (sk_low,)
        hit = _count_alias_occurrences(text_lower, aliases) > 0
        skill_hit_cache[sk_low] = hit
        return hit

    scored: list[tuple[float, dict[str, Any]]] = []

    for prof in profiles:
        title = prof["jobTitle"]
        hard = prof["hardSkills"]
        must = prof["mustHaveSkills"] or hard[:4]
        soft = prof["softSkills"]

        matched_must: list[str] = []
        matched_other: list[str] = []

        for sk in must:
            if _has_skill(sk):
                matched_must.append(sk)

        must_low_set = {m.lower() for m in must}
        for sk in [*hard, *soft]:
            if sk.lower() in must_low_set:
                continue
            if _has_skill(sk):
                matched_other.append(sk)

        must_ratio = (len(matched_must) / len(must)) if must else 0.0
        other_pool_len = max(1, len(hard) + len(soft) - len(must))
        other_ratio = len(matched_other) / other_pool_len

        # Title keyword overlap boost (captures exact role titles like "Network Engineer", "Accounting")
        title_tokens = {
            tok for tok in _TOKEN_RE.findall(title.lower())
            if tok not in ("developer", "engineer", "officer", "specialist", "staff", "senior", "junior", "ระดับ", "เจ้าหน้าที่", "พนักงาน")
        }
        title_hits = len(title_tokens & resume_tokens)
        title_boost = min(0.20, title_hits * 0.08)

        total_matched = len(matched_must) + len(matched_other)
        if total_matched == 0 and title_hits == 0:
            continue

        # Discount generic 1-skill fallback profiles (e.g. only ["Excel"]) so specialized
        # multi-skill matches (e.g. Python + SQL + Power BI) always surface above them.
        specificity = 0.55 if (len(must) <= 1 and len(matched_must) <= 1 and title_hits == 0) else 1.0
        raw_score = (0.65 * must_ratio + 0.25 * other_ratio + title_boost) * 100.0 * specificity
        final_score = round(min(99.0, max(15.0, raw_score)), 1)

        all_matched = [*matched_must, *matched_other]
        details: dict[str, float] = {}
        if must:
            details[f"ตรงทักษะหลัก {len(matched_must)}/{len(must)}"] = float(len(matched_must))
        if all_matched:
            details[", ".join(all_matched[:3])] = float(len(all_matched))

        scored.append(
            (
                final_score,
                {
                    "job_id": prof["id"],
                    "position": title,
                    "final_score": final_score,
                    "total_score": float(total_matched),
                    "full_score": float(len(hard) + len(soft)),
                    "score_details": details,
                    "matched_preview": ", ".join(all_matched[:4]),
                    "must_summary": f"ตรงทักษะหลัก {len(matched_must)}/{len(must)}" if must else "",
                    "_min_exp": float(prof.get("minExperienceYears") or 0.0),
                },
            )
        )

    def _rank_key(pair: tuple[float, dict[str, Any]]) -> tuple[float, int, float, float]:
        score_val, item = pair
        min_exp = float(item.get("_min_exp") or 0.0)
        meets_exp = 1 if (exp_years is None or min_exp <= 0 or (exp_years + 0.25) >= min_exp) else 0
        return (score_val, meets_exp, float(item["total_score"]), -min_exp)

    scored.sort(key=_rank_key, reverse=True)

    # Pick diverse top-N roles (avoid duplicate titles like 4x "Backend Developer")
    picked: list[dict[str, Any]] = []
    seen_bases: set[str] = set()
    for _, item in scored:
        base = _title_base_key(item["position"])
        if exclude_base and base == exclude_base:
            continue
        if base in seen_bases:
            continue
        seen_bases.add(base)
        clean_item = {k: v for k, v in item.items() if k != "_min_exp"}
        picked.append(clean_item)
        if len(picked) >= limit:
            break

    return picked, len(profiles)

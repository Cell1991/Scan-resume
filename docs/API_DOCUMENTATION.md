# เอกสารสรุปการใช้งาน API และแนวทางการประยุกต์ใช้ — ระบบ iScan

เอกสารนี้สรุปโครงสร้างการเชื่อมต่อ API ทั้งหมดของระบบ **iScan (AI Resume Scanner & ATS Optimizer)** ครอบคลุมทั้งฝั่ง **API Gateway (`:4000`)** และ **Python AI/OCR Worker (`:8000`)** พร้อมแผนภาพสถาปัตยกรรม และคำแนะนำการประยุกต์ใช้งานจริงในแต่ละจุดของระบบ

---

## 1. ภาพรวมสถาปัตยกรรมระบบ (System Architecture)

![iScan Resume Scanner System Architecture](./images/iscan-architecture.jpg)

ระบบแบ่งการทำงานออกเป็น 3 ชั้นหลัก (ใช้ **MongoDB** เป็น Single Source of Truth ร่วมกันทั้ง Gateway และ Python Worker):
1. **Web UI (`apps/web-vue2` พอร์ต `3000`)** — หน้าเว็บสำหรับ HR จัดการการสแกน, ดูประวัติ, และตั้งค่าเกณฑ์ โดยเรียก API ทั้งหมดผ่าน Gateway (`http://127.0.0.1:4000`)
2. **API Gateway (`apps/gateway` พอร์ต `4000`)** — จัดการข้อมูล **ประวัติการสแกน (`scans`)** และ **เกณฑ์ตำแหน่งงาน (`job_criteria`)** บน **MongoDB** ส่วนงานประมวลผลไฟล์/AI จะ Proxy ต่อไปยัง Python Worker
3. **AI & OCR Worker (`apps/api` พอร์ต `8000`)** — ประมวลผลเอกสาร (PDF/DOCX/Image), ส่งภาพทำ OCR ผ่าน UAT API (`POST /api/v1/ocr`), ตัดรูปผู้สมัคร, คำนวณคะแนน, วิเคราะห์ HR Verdict และเชื่อมต่อ MongoDB (`job_criteria`, `scans`, `catalog_meta`, `uat_recommend_cache`, `uat_resume_job_scores`) โดยตรงพร้อม In-memory TTL Cache 30 วินาที

### ลำดับการสื่อสาร (API Flow Overview)

```mermaid
sequenceDiagram
    autonumber
    actor HR as HR / ผู้ใช้งาน (Vue 2 :3000)
    participant GW as API Gateway (Express :4000)
    participant DB as MongoDB (Single Source of Truth)
    participant PY as AI/OCR Worker (FastAPI :8000)
    participant UAT as UAT Job AI (Read-Only)

    HR->>GW: POST /api/scan (อัปโหลดไฟล์ + เกณฑ์)
    GW->>PY: Proxy multipart ไป /api/scan
    PY->>UAT: POST /api/v1/ocr (กรณีไฟล์ภาพ/สแกน)
    UAT-->>PY: ข้อความที่อ่านได้
    PY-->>GW: คืน ScanReport (คะแนน, HR Verdict, รูป, extractedText)
    GW-->>HR: ส่งผลลัพธ์กลับหน้าเว็บ

    HR->>GW: POST /api/scans/check-duplicates (ตรวจผู้สมัครซ้ำ)
    GW->>DB: Query ชื่อ/อีเมล ใน scans
    DB-->>GW: รายการที่เคยบันทึก
    GW-->>HR: แจ้งเตือนผู้สมัครซ้ำ

    HR->>GW: POST /api/scans (กดบันทึกผู้สมัคร)
    GW->>DB: บันทึก ScanHistory ลง MongoDB
    DB-->>GW: 201 Created

    Note over PY,UAT: Background Sync ทุก 6 ชม. หรือกด Sync เอง
    HR->>GW: POST /api/criteria/sync
    GW->>PY: POST /api/criteria/sync
    PY->>UAT: POST /api/v1/scoring-all (ดึงรายการตำแหน่งงาน Read-Only)
    UAT-->>PY: รายการงาน
    PY->>DB: อัปเดต job_criteria & catalog_meta ใน MongoDB โดยตรง
    PY-->>GW: ส่งสรุปผล Sync กลับ
```

### โครงสร้างฐานข้อมูลกลาง (ERD — Unified MongoDB)

![iScan ERD Unified MongoDB](./images/fig5_erd_mongodb.png)

---

## 2. สารบัญ API ทั้งหมด (23 Endpoints)

| กลุ่ม | Endpoint | ทำงานที่ | หน้าที่หลัก |
|---|---|---|---|
| **System** | `GET /health` | Gateway & API | ตรวจสอบสถานะเซิร์ฟเวอร์และฐานข้อมูล |
| **Scan & Scoring** | `POST /api/scan` | Proxy → API | สแกนเรซูเม่ 1 ไฟล์แบบครบวงจร |
| | `POST /api/scan/batch` | Proxy → API | สแกนหลายไฟล์พร้อมกัน (สูงสุด 30 ไฟล์) + จัดอันดับ |
| | `POST /api/scan/reevaluate` | Proxy → API | ประเมิน `ScanReport` เดิมกับตำแหน่งใหม่ทันที (ไม่ OCR ซ้ำ) |
| | `POST /api/rescore` | Proxy → API | คำนวณคะแนนใหม่แบบ Real-time จากข้อความล้วน |
| **Parse / Match / AI** | `POST /api/parse` | Proxy → API | แกะข้อความ + ตรวจ ATS layout (ยังไม่คิดคะแนน) |
| | `POST /api/match` | Proxy → API | จับคู่ `resume_text` กับ `job_description` ดู Skill Gap |
| | `POST /api/critique` | Proxy → API | วิจารณ์เรซูเม่เชิงลึกด้วย AI / Rule-based |
| | `POST /api/ai/recommend-jobs` | Proxy → API | แนะนำตำแหน่งงานที่เหมาะกับผู้สมัคร (< 20ms) |
| **JD & Skills** | `GET /api/skills` | Proxy → API | ดึงคลัง Hard Skills / Soft Skills มาตรฐาน |
| | `POST /api/jd/extract` | Proxy → API | ดึงและสกัดทักษะจาก URL ประกาศรับสมัครงาน |
| | `POST /api/jd/extract-text` | Proxy → API | สกัดชื่อตำแหน่ง, Must-Have, ประสบการณ์จากข้อความ JD |
| **Job Criteria** | `GET /api/criteria` | Gateway (+API) | ดึงรายการเกณฑ์ตำแหน่งงานทั้งหมด |
| | `POST /api/criteria/sync` | Gateway → API | ซิงก์ตำแหน่งงานจากระบบ UAT (Read-Only) |
| | `POST /api/criteria` | Gateway (+Mirror) | สร้างเกณฑ์ตำแหน่งงานใหม่ (Custom) |
| | `PUT /api/criteria/:profileId` | Gateway (+Mirror) | แก้ไขเกณฑ์ตำแหน่งงาน |
| | `DELETE /api/criteria/:profileId` | Gateway (+Mirror) | ลบเกณฑ์ตำแหน่งงาน |
| **History & HR** | `POST /api/scans` | Gateway (API มี SQLite) | บันทึกผลสแกนลงประวัติผู้สมัคร |
| | `GET /api/scans` | Gateway (API มี SQLite) | ค้นหาและดึงรายการประวัติการสแกน |
| | `GET /api/scans/:id` | Gateway (API มี SQLite) | ดูรายละเอียดประวัติการสแกนรายคนฉบับเต็ม |
| | `PATCH /api/scans/:id` | Gateway (API มี SQLite) | อัปเดตสถานะ HR, โน้ต, และ Scorecard สัมภาษณ์ |
| | `DELETE /api/scans/:id` | Gateway (API มี SQLite) | ลบประวัติการสแกน |
| | `POST /api/scans/check-duplicates` | Gateway | ตรวจสอบผู้สมัครซ้ำจาก Email และชื่อ-นามสกุล |

---

## 3. รายละเอียด API แต่ละกลุ่ม และแนวทางการประยุกต์ใช้

### กลุ่มที่ 1: System Health Check

#### 1.1 `GET /health`
- **ปลายทาง**: Gateway `http://127.0.0.1:4000/health` และ Python API `http://127.0.0.1:8000/health`
- **Response**:
  - Gateway: `{ "status": "ok", "service": "iscan-gateway", "mongoReadyState": 1, "pythonWorkerUrl": "..." }`
  - Python API: `{ "status": "ok", "version": "0.2.0" }`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้เป็น **Health Probe** สำหรับ Docker/PM2/Load Balancer เพื่อตรวจสอบว่าทั้ง MongoDB (`mongoReadyState === 1`) และ Python Worker พร้อมใช้งานก่อนรับงานสแกน
  - แสดงสถานะมุมล่างหรือหน้า Settings ใน Frontend เพื่อแจ้งเตือน HR ทันทีหาก Python Worker หรือฐานข้อมูลหลุดการเชื่อมต่อ

---

### กลุ่มที่ 2: Resume Scanning & Real-time Scoring

```mermaid
flowchart TD
    A["ไฟล์ PDF / DOCX / Image"] -->|"validate_upload_bytes (<=10MB, <=10 หน้า)"| B["parse_resume_bytes (PDF/DOCX/OCR)"]
    B --> C["segment_sections & extract_bullets"]
    C --> D["_match_and_score (70/30 Must-Have Split)"]
    D --> E["apply_experience_penalty (หักสูงสุด 15 คะแนน)"]
    E --> F["build_hr_decision & extract_application_form & photo"]
    F --> G["ScanReport JSON"]
```

#### 2.1 `POST /api/scan`
- **รูปแบบ**: `multipart/form-data`
- **Parameters**:
  - `file` (จำเป็น): ไฟล์ `.pdf`, `.docx`, `.png`, `.jpg`, `.jpeg` (Gateway รับสูงสุด `12MB`, Python API ตรวจ OWASP Limit `10MB`, PDF ไม่เกิน `10 หน้า`)
  - `job_title`, `job_description` (ทางเลือก): ชื่อตำแหน่งและรายละเอียดงาน
  - `required_hard_skills`, `required_soft_skills`, `must_have_skills`, `nice_to_have_skills`: รายชื่อทักษะ (ส่งเป็น JSON array string หรือคั่นด้วย `,`)
  - `min_experience_years` (`float`): ประสบการณ์ขั้นต่ำ (ปี)
- **Response (`ScanReport`)**: คะแนนรวม (`0-100`), เกรด (`A-F`), `atsPassed`, `metrics` 3 ด้าน (โครงสร้างเอกสาร, ทักษะและคีย์เวิร์ด, การเล่าผลงาน), `info` (ชื่อ, อายุ, อีเมล, เบอร์, ภาษา), `hardSkills`/`softSkills` (matched/missing), `hrDecision` (verdict + คำถามสัมภาษณ์), `candidateProfile`, `applicationForm` (พร้อม `photo` แบบ JPEG Data URL), และ `extractedText`
- **การประยุกต์ใช้กับระบบ**:
  - เป็น **Endpoint หลักของหน้า `ScannerView.vue`** โดย Frontend (`store/index.js`) จะส่งไฟล์เข้าคิวสแกนทีละไม่เกิน 3 ไฟล์พร้อมกัน (`MAX_PARALLEL_SCANS = 3`) เพื่อป้องกันคอขวดของ OCR
  - ใช้ `applicationForm` และ `photo` ที่ได้ไปแสดงเป็นการ์ดผู้สมัครและแบบฟอร์มใบสมัครอัตโนมัติ (HR ไม่ต้องพิมพ์ข้อมูลซ้ำ)

#### 2.2 `POST /api/scan/batch`
- **รูปแบบ**: `multipart/form-data`
- **Parameters**:
  - `files`: รายการไฟล์สูงสุด **30 ไฟล์ต่อครั้ง**
  - ฟิลด์เกณฑ์กลางเหมือน `/api/scan` + `item_criteria_json` (JSON array สำหรับกำหนดเกณฑ์แยกเฉพาะบางไฟล์ใน batch เดียวกัน)
- **Response (`BatchScanResponse`)**: สรุปจำนวนสำเร็จ/ล้มเหลว, จำนวน `strong_match` / `consider`, และรายการ `items` ที่ **จัดเรียงอันดับ (Rank)** ให้แล้วตาม `verdict` → อัตราส่วน `must_have` → `score`
- **การประยุกต์ใช้กับระบบ**:
  - เหมาะสำหรับ **Bulk Import / API Integration** ที่ส่งเรซูเม่ทั้งโฟลเดอร์เข้ามาทีเดียวแล้วต้องการ Leaderboard จัดอันดับทันทีใน 1 Request (เช่น รับไฟล์จากอีเมลรับสมัครงานหรือ Google Drive แล้วสรุปผลส่งเข้า Slack/Line Notify)
  - รองรับการสแกนไฟล์หลายตำแหน่งพร้อมกันในรอบเดียวผ่าน `item_criteria_json`

#### 2.3 `POST /api/scan/reevaluate`
- **รูปแบบ**: `application/json`
- **Body**: `{ "report": <ScanReport เดิม>, "job_title": "...", "job_description": "...", "required_hard_skills": [...], "required_soft_skills": [...], "must_have_skills": [...], "nice_to_have_skills": [...], "min_experience_years": 0 }`
- **Response**: `ScanReport` ฉบับใหม่ที่อัปเดตคะแนน, Skill Gap, และ `hrDecision` ตามตำแหน่งใหม่ โดยใช้ `extractedText` เดิม
- **การประยุกต์ใช้กับระบบ**:
  - ใช้เมื่อ HR **เปลี่ยนตำแหน่งงานที่ต้องการเทียบ** ในหน้าผลสแกน หรือคลิกเลือกตำแหน่งงานจาก **"ตำแหน่งแนะนำ (Job Recommendations)"** เพื่อดูว่าผู้สมัครคนเดิมเหมาะกับตำแหน่งอื่นแค่ไหน **ภายในเสี้ยววินาที** โดยไม่ต้องอัปโหลดไฟล์หรือรัน OCR ใหม่

#### 2.4 `POST /api/rescore`
- **รูปแบบ**: `application/json`
- **Body**: `{ "resume_text": "...", "job_title": "...", "job_description": "...", "required_hard_skills": [...], "required_soft_skills": [...] }`
- **Response (`RescoreResponse`)**: `score` (75% skill match + 25% bullet impact), `grade`, `ats_passed`, `bullet_impact_score`, `hardSkills`, `softSkills`, `keywordComparison`
- **การประยุกต์ใช้กับระบบ**:
  - ประยุกต์ทำฟีเจอร์ **"Live Resume Editor / ATS Optimizer"** ให้ผู้สมัครหรือ HR แก้ไขข้อความใน `extractedText` แล้วคำนวณคะแนนอัปเดตแบบ Real-time ทันทีโดยไม่สร้างภาระให้ระบบ OCR

---

### กลุ่มที่ 3: Parsing, Skill Matching, Critique & Job Recommendation

#### 3.1 `POST /api/parse`
- **รูปแบบ**: `multipart/form-data` (`file`)
- **Response (`ParsedResume`)**: คืนเฉพาะผลแกะเอกสาร (`raw_text`, `ats_check`, `metadata`, `contact`, `sections`, `bullets`) โดย **ไม่คิดคะแนนเทียบตำแหน่งงาน**
- **การประยุกต์ใช้กับระบบ**:
  - เหมาะสำหรับใช้เป็นขั้นตอน **Pre-flight Check** เพื่อตรวจคุณภาพไฟล์เรซูเม่ก่อน (เช่น ตรวจว่าเป็นไฟล์สแกนหรือไม่, ATS อ่านออกไหม, ดึงข้อมูลติดต่อได้ครบหรือไม่) หรือใช้แยกบริการ Document Parsing ไปให้ระบบ HRIS อื่นใช้งานต่อ

#### 3.2 `POST /api/match`
- **รูปแบบ**: `application/json` (`{ "resume_text": "...", "job_description": "..." }`)
- **Response (`SkillGapResult`)**: `match_score`, `grade`, `ats_passed`, `matched_hard_skills`, `missing_hard_skills`, `matched_soft_skills`, `missing_soft_skills`, `keyword_comparison`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้สำหรับทดสอบความเข้ากันได้ระหว่างข้อความเรซูเม่กับข้อความ JD ดิบแบบ Lightweight (ไม่ต้องสร้าง Profile เกณฑ์ในระบบก่อน)

#### 3.3 `POST /api/critique`
- **รูปแบบ**: `application/json` (`{ "resume_text": "...", "job_description": "..." }`)
- **Response (`CritiqueResult`)**: `weak_action_verbs` (คำกริยาที่ควรปรับ), `quantification_tips` (จุดที่ขาดตัวเลขวัดผล), `hr_strengths`, `hr_weaknesses`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้เมื่อต้องการ **AI Resume Coaching** เชิงลึก (เรียก Gemini / OpenAI ถ้าตั้งค่า key ไว้ หรือใช้ rule-based fallback อัตโนมัติ) เพื่อนำไปสร้าง Feedback ส่งให้ผู้สมัครปรับปรุงเรซูเม่ หรือเป็นจุดสังเกตให้ HR ก่อนสัมภาษณ์

#### 3.4 `POST /api/ai/recommend-jobs`
- **รูปแบบ**: `application/json` (`{ "resume_text": "...", "limit": 4, "exclude_title": "...", "ats_score": 80 }`)
- **Response (`RecommendJobsResponse`)**: รายการตำแหน่งงานจากแคตตาล็อก SQLite ที่ผู้สมัครคนนี้ได้คะแนนสูงสุด พร้อม `final_score`, `matched_preview`, `must_summary`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้ในหน้าผลสแกนเพื่อทำ **Talent Redirection**: หากผู้สมัครไม่ผ่านเกณฑ์ตำแหน่งที่สมัครมา ระบบจะแนะนำตำแหน่งงานอื่นในบริษัทที่ตรงกับทักษะของเขามากที่สุดภายใน `< 20ms` และเมื่อ HR คลิกเลือกตำแหน่งแนะนำ ก็สามารถยิง `POST /api/scan/reevaluate` เพื่อเปิดดูรายงานฉบับเต็มของตำแหน่งนั้นได้ทันที

---

### กลุ่มที่ 4: Job Description (JD) Extraction & Skills Catalog

#### 4.1 `GET /api/skills`
- **Response (`SkillsCatalogResponse`)**: `{ "hard_skills": [...], "soft_skills": [...] }`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้โหลดรายการทักษะมาตรฐาน (Canonical Skills) มาทำเป็น **Autocomplete / Tag Selector** ในหน้าตั้งค่าเกณฑ์ (`CriteriaView.vue`) เพื่อให้ชื่อทักษะตรงกับพจนานุกรมของ Scoring Engine 100%

#### 4.2 `POST /api/jd/extract`
- **รูปแบบ**: `application/json` (`{ "url": "https://..." }`)
- **Response (`JdExtractResponse`)**: `title`, `raw_text` (สูงสุด 15,000 ตัวอักษร), `extracted_hard_skills`, `extracted_soft_skills`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้ทำฟีเจอร์ **"Import JD from URL"** ในหน้าตั้งค่าเกณฑ์ โดย HR แค่วางลิงก์ประกาศรับสมัครงาน ระบบจะดึงข้อความและสกัดทักษะให้อัตโนมัติ (มีระบบป้องกัน SSRF บล็อก IP ภายใน/localhost อย่างปลอดภัย)

#### 4.3 `POST /api/jd/extract-text`
- **รูปแบบ**: `application/json` (`{ "text": "..." }`)
- **Response (`JdTextExtractResponse`)**: `position`, `extracted_hard_skills`, `must_have_skills`, `extracted_soft_skills`, `min_experience_years`, `details`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้ทำฟีเจอร์ **"Paste JD & Auto-Fill Criteria"** ในหน้า `CriteriaView.vue` — HR ก๊อปปี้ข้อความประกาศรับสมัครงานมาวาง ระบบจะแยกให้เลยว่าทักษะไหนคือ Must-Have (weight >= 4), ทักษะไหนคือ Nice-to-Have และต้องการประสบการณ์กี่ปี (รองรับทั้งสาย IT และ Non-IT ผ่าน UAT AI พร้อม fallback แบบ local)

---

### กลุ่มที่ 5: Job Criteria Management (จัดการเกณฑ์ตำแหน่งงาน)

#### 5.1 `GET /api/criteria`
- **Query Params**: `q` (ค้นหาชื่อตำแหน่ง/หมวดหมู่/ทักษะ), `limit` (ค่าเริ่มต้น 600, สูงสุด 1000)
- **การประยุกต์ใช้กับระบบ**:
  - โหลดรายการตำแหน่งงานทั้งหมดมาแสดงใน **RolePicker** หน้าสแกน และตารางจัดการเกณฑ์ใน `CriteriaView.vue` (หาก MongoDB ว่าง Gateway จะดึงจาก Python Worker ให้อัตโนมัติ)

#### 5.2 `POST /api/criteria/sync`
- **การประยุกต์ใช้กับระบบ**:
  - ปุ่ม **"ซิงก์ตำแหน่งงานจากระบบกลาง (UAT)"** — ดึงตำแหน่งงานล่าสุดจากระบบ UAT แบบ Read-Only มาอัปเดตลง SQLite และ MongoDB โดย **ไม่เขียนทับ** เกณฑ์ที่ HR แก้ไขไว้เอง (`isCustom: true`)

#### 5.3 `POST /api/criteria` / `PUT /api/criteria/:profileId` / `DELETE /api/criteria/:profileId`
- **Body (POST/PUT)**: `jobTitle`, `category`, `hardSkills`, `mustHaveSkills`, `softSkills`, `minExperienceYears`, `maxSalaryBudget`, `minToeicScore`
- **การประยุกต์ใช้กับระบบ**:
  - ให้ HR สร้าง/แก้ไข/ลบเกณฑ์เฉพาะของทีมตัวเองได้อิสระ Gateway จะบันทึกข้อมูลหลักลง MongoDB และทำ best-effort mirror ไปยัง Python Worker เพื่อให้ `POST /api/ai/recommend-jobs` นำเกณฑ์ที่อัปเดตไปคำนวณแนะนำงานได้สอดคล้องกัน

---

### กลุ่มที่ 6: Scan History & Duplicate Detection (ประวัติและกระบวนการสรรหา)

#### 6.1 `POST /api/scans`
- **Body**: `{ "filename": "...", "job_title": "...", "status": "new", "notes": "...", "report": <ScanReport> }`
- **การประยุกต์ใช้กับระบบ**:
  - ใช้เมื่อ HR กด **"บันทึกผู้สมัคร / Shortlist"** จากหน้าสแกนเพื่อเก็บผลวิเคราะห์ฉบับเต็มลง MongoDB (`scans` collection)

#### 6.2 `GET /api/scans` & `GET /api/scans/:id`
- **Query Params (`GET /api/scans`)**: `q` (ค้นชื่อ, อีเมล, ชื่อไฟล์, ตำแหน่ง, โน้ต), `job_title`, `status`, `limit`
- **การประยุกต์ใช้กับระบบ**:
  - `GET /api/scans` ใช้สร้างตาราง **Candidate Pipeline** ในหน้า `HistoryView.vue` และ Export ตารางผลลัพธ์
  - `GET /api/scans/:id` ใช้เปิดดูรายละเอียดรายงาน, รูป, และใบสมัครย้อนหลังของแต่ละคน

#### 6.3 `PATCH /api/scans/:id` & `DELETE /api/scans/:id`
- **Body (`PATCH`)**: `{ "status": "shortlisted" | "interview" | "rejected" | "new", "notes": "...", "interviewScorecard": [{ "question": "...", "tag": "...", "rating": 1-5, "comment": "..." }], "interviewerName": "..." }`
- **การประยุกต์ใช้กับระบบ**:
  - อัปเดตสถานะผู้สมัครใน Pipeline, บันทึกโน้ต HR, และบันทึก **แบบประเมินสัมภาษณ์ (Interview Scorecard)** จากคำถามที่ระบบ AI เสนอให้ใน `hrDecision.interview_questions`

#### 6.4 `POST /api/scans/check-duplicates`
- **Body**: `{ "emails": ["..."], "names": ["..."] }` (รวมกันสูงสุด 500 รายการ; ใช้ `POST` เพื่อไม่ให้ข้อมูลส่วนบุคคล PII หลุดไปใน URL/Access Log)
- **Response**: `{ "matches": [{ "matched_by": "email"|"name", "value": "...", "id": "...", "candidate_name": "...", "job_title": "...", "status": "...", "created_at": "..." }] }`
- **การประยุกต์ใช้กับระบบ**:
  - เรียกอัตโนมัติหลังสแกนเสร็จใน `store/index.js` เพื่อแจ้งเตือน HR ว่าผู้สมัครคนนี้ **เคยส่งเรซูเม่มาแล้ว** หรือเคยถูก `rejected` / `interview` ในตำแหน่งอื่นมาก่อน ช่วยลดการนัดสัมภาษณ์ซ้ำซ้อน

---

## 4. สรุปการจับคู่ Use-Case กับ API เพื่อต่อยอดระบบ

| สถานการณ์ / ฟีเจอร์ที่ต้องการต่อยอด | ลำดับการเรียกใช้ API |
|---|---|
| **1. สแกนเรซูเม่ + เช็กซ้ำ + บันทึกประวัติ** | `POST /api/scan` → `POST /api/scans/check-duplicates` → `POST /api/scans` |
| **2. คัดกรองผู้สมัครไม่ผ่านตำแหน่งเดิม ไปลงตำแหน่งอื่น** | `POST /api/ai/recommend-jobs` → (HR เลือกงานแนะนำ) → `POST /api/scan/reevaluate` |
| **3. สร้างเกณฑ์งานใหม่อัตโนมัติจากประกาศงาน** | `POST /api/jd/extract` (จาก URL) หรือ `POST /api/jd/extract-text` (จากข้อความ) → `POST /api/criteria` |
| **4. ระบบรับสมัครงานอัตโนมัติจากอีเมล/Google Drive** | `POST /api/scan/batch` (ส่งทีละ 30 ไฟล์) → คัดคนที่ `verdict === "strong_match"` → `POST /api/scans` |
| **5. ห้องสัมภาษณ์ HR (บันทึกคะแนนรายข้อ)** | `GET /api/scans/:id` (อ่าน `interview_questions`) → `PATCH /api/scans/:id` (ส่ง `interviewScorecard` + `status`) |
| **6. Live Resume Checker สำหรับฝั่งผู้สมัคร** | `POST /api/parse` (ตรวจ ATS) → `POST /api/rescore` (แก้ข้อความแล้วคำนวณคะแนนสด) → `POST /api/critique` |

# เอกสารอธิบายโครงสร้างฐานข้อมูลระบบ iScan (Database & Table Description)

เอกสารฉบับนี้จัดทำขึ้นเพื่ออธิบายรายละเอียดโครงสร้างตาราง (Schema), ชนิดข้อมูล (Data Type), คีย์และดัชนี (Keys & Indexes) รวมถึงความสัมพันธ์ระหว่างตารางทั้งหมดในระบบ **iScan** โดยอ้างอิงจากโมเดลและสคีมาที่ใช้งานจริงในโค้ดเบส

---

## 1. ภาพรวมสถาปัตยกรรมฐานข้อมูล (Database Architecture Overview)

ระบบ iScan แบ่งการจัดเก็บข้อมูลออกเป็น **2 ส่วนหลัก** ตามหน้าที่ของบริการ:

| ฐานข้อมูล | บริการที่ดูแล | หน้าที่หลัก | จำนวนตาราง / Collection |
| :--- | :--- | :--- | :---: |
| **MongoDB** | Express Gateway (`:4000`) | จัดเก็บเกณฑ์ตำแหน่งงาน, ประวัติผู้สมัคร, ผลคะแนนสัมภาษณ์ และสถานะการซิงก์หลักของระบบ | 3 Collections + 1 Embedded Subdocument |
| **SQLite** | Python FastAPI (`:8000`) | จัดเก็บคลังตำแหน่งงานสำหรับระบบแนะนำงาน (Job Recommender), แคชผลคะแนนจาก UAT และตารางประวัติสำรองฝั่ง Worker | 5 Tables |

---

## 2. รายละเอียดตารางฝั่ง MongoDB (Express Gateway :4000)

### 2.1 `job_criteria` (Mongoose Model: `JobCriteria`)
* **วัตถุประสงค์:** จัดเก็บเกณฑ์การคัดกรองและให้คะแนนสำหรับแต่ละตำแหน่งงาน (ทั้งตำแหน่งที่ซิงก์มาจาก UAT และตำแหน่งที่ HR สร้าง/แก้ไขเอง)
* **ไฟล์อ้างอิง:** `apps/gateway/src/models/JobCriteria.js`
* **ดัชนี (Indexes):** `profileId` (Unique Index), `jobTitle`, `category`, `isCustom`

| ชื่อฟิลด์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `_id` | `ObjectId` | **PK** | สร้างอัตโนมัติ | รหัสเอกสารหลักของ MongoDB |
| `profileId` | `String` | **UK / IDX** | `required: true` | รหัสโปรไฟล์ตำแหน่งงาน (ไม่ซ้ำกัน ใช้เชื่อมโยงกับ `company_jobs.id`) |
| `uatJobId` | `String` | — | `""` | รหัสตำแหน่งงานอ้างอิงจากระบบ UAT Job Scoring AI |
| `jobTitle` | `String` | **IDX** | `required: true` | ชื่อตำแหน่งงาน (เช่น `Backend Engineer`) |
| `category` | `String` | **IDX** | `"อื่นๆ"` | หมวดหมู่งานสำหรับจัดกลุ่มในหน้าตั้งค่าเกณฑ์ |
| `hardSkills` | `String[]` | — | `[]` | รายการทักษะเฉพาะทางทั้งหมดที่ต้องการ |
| `mustHaveSkills` | `String[]` | — | `[]` | ทักษะหลักที่ขาดไม่ได้ (Subset ของทักษะสำหรับคิดน้ำหนักคะแนน) |
| `softSkills` | `String[]` | — | `[]` | ทักษะด้านการทำงานร่วมกันและบุคลิกภาพ |
| `minExperienceYears` | `Number` | — | `0`, `min: 0` | จำนวนปีประสบการณ์ขั้นต่ำที่ต้องการ |
| `maxSalaryBudget` | `Number` | — | `0`, `min: 0` | เพดานงบประมาณเงินเดือน (`0` หมายถึงไม่ระบุ) |
| `minToeicScore` | `Number` | — | `0`, `0..990` | คะแนน TOEIC ขั้นต่ำที่กำหนด (`0` หมายถึงไม่ระบุ) |
| `categories` | `String[]` | — | `[]` | หมวดหมู่ย่อยหรือกลุ่มเกณฑ์จาก UAT |
| `source` | `String` | — | `"custom"` (`"uat"` \| `"custom"`) | แหล่งที่มาของตำแหน่งงาน (ซิงก์จาก UAT หรือสร้างเอง) |
| `isCustom` | `Boolean` | **IDX** | `false` | ระบุว่าเป็นตำแหน่งที่ HR สร้าง/ปรับแต่งเองหรือไม่ |
| `created_at` | `Date` | — | Auto Timestamp | วันและเวลาที่สร้างข้อมูล |
| `updated_at` | `Date` | — | Auto Timestamp | วันและเวลาที่แก้ไขล่าสุด |

---

### 2.2 `catalog_meta` — MongoDB (Mongoose Model: `CatalogMeta`)
* **วัตถุประสงค์:** บันทึกสถานะและเวลาล่าสุดของการซิงก์คลังตำแหน่งงานจาก UAT ในฝั่ง Gateway
* **ไฟล์อ้างอิง:** `apps/gateway/src/models/JobCriteria.js`

| ชื่อฟิลด์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `_id` | `ObjectId` | **PK** | สร้างอัตโนมัติ | รหัสเอกสารหลักของ MongoDB |
| `key` | `String` | **UK** | `required: true` | คีย์ระบุรายการ Metadata (Unique) |
| `last_synced_at` | `String \| null` | — | `null` | เวลาที่ซิงก์ข้อมูลล่าสุด (ISO 8601 String) |
| `uat_raw_total` | `Number` | — | `0` | จำนวนตำแหน่งงานดิบทั้งหมดที่ดึงได้จาก UAT |
| `createdAt` | `Date` | — | Auto Timestamp | วันและเวลาที่สร้างระเบียน |
| `updatedAt` | `Date` | — | Auto Timestamp | วันและเวลาที่อัปเดตระเบียนล่าสุด |

---

### 2.3 `scans` (Mongoose Model: `ScanHistory`)
* **วัตถุประสงค์:** จัดเก็บประวัติการสแกนเรซูเม่ของผู้สมัครแต่ละคน ผลคะแนนความเหมาะสม สถานะการคัดเลือก โน้ต และรายงานฉบับเต็ม
* **ไฟล์อ้างอิง:** `apps/gateway/src/models/ScanHistory.js`
* **ดัชนี (Indexes):** `candidate_name`, `email`, `job_title`, `status`, Compound Index `{ email: 1, created_at: -1 }` (สำหรับตรวจผู้สมัครซ้ำ)

| ชื่อฟิลด์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `_id` | `ObjectId` | **PK** | สร้างอัตโนมัติ | รหัสประวัติการสแกน |
| `candidate_name` | `String` | **IDX** | `"ผู้สมัคร"` | ชื่อ-นามสกุลผู้สมัคร |
| `email` | `String` | **IDX** | `""` | อีเมลผู้สมัคร (ใช้จับคู่ตรวจประวัติซ้ำ) |
| `job_title` | `String` | **IDX** | `""` | ชื่อตำแหน่งงานที่ใช้ประเมิน |
| `filename` | `String` | — | `""` | ชื่อไฟล์เรซูเม่ต้นฉบับที่อัปโหลด |
| `score` | `Number` | — | `0`, `0..100` | คะแนนรวมความเหมาะสม (เต็ม 100) |
| `atsPassed` | `Boolean` | — | `false` | ผลการประเมินโครงสร้างเอกสาร (ATS) ว่าผ่านหรือไม่ |
| `status` | `String` | **IDX** | `"new"` | สถานะผู้สมัคร: `new`, `shortlisted`, `interview`, `rejected` |
| `notes` | `String` | — | `""` | บันทึกเพิ่มเติมจาก HR / ผู้สัมภาษณ์ |
| `interviewerName` | `String` | — | `""`, `maxlength: 200` | ชื่อผู้สัมภาษณ์ |
| `interviewScorecard` | `Subdoc[]` | — | `[]` (`0..50` รายการ) | รายการคะแนนสัมภาษณ์รายข้อ (ฝังอยู่ในเอกสาร) |
| `report` | `Mixed` | — | `required: true` | ข้อมูลรายงานการสแกนฉบับเต็ม (`ScanReport` JSON) |
| `created_at` | `Date` | **IDX** | Auto Timestamp | วันและเวลาที่บันทึกประวัติ |
| `updated_at` | `Date` | — | Auto Timestamp | วันและเวลาที่แก้ไขล่าสุด |

---

### 2.4 `interviewScorecard` (Embedded Subdocument ภายใน `scans`)
* **วัตถุประสงค์:** เก็บคะแนนและคำอธิบายประกอบการสัมภาษณ์รายคำถามของผู้สมัครแต่ละคน (สูงสุด `50` ข้อต่อ 1 ใบสแกน)
* **ไฟล์อ้างอิง:** `apps/gateway/src/models/ScanHistory.js` (`_id: false`)

| ชื่อฟิลด์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `question` | `String` | — | `""`, `maxlength: 500` | ข้อคำถามที่ใช้สัมภาษณ์ |
| `tag` | `String` | — | `""`, `maxlength: 100` | หมวดหมู่ของคำถาม (เช่น Technical, Soft Skill) |
| `rating` | `Number` | — | `required: true`, `1..5` | คะแนนประเมินระดับ `1` ถึง `5` |
| `comment` | `String` | — | `""`, `maxlength: 2000` | ความเห็นเพิ่มเติมของผู้สัมภาษณ์ต่อข้อนั้น |

---

## 3. รายละเอียดตารางฝั่ง SQLite (Python FastAPI Worker :8000)

### 3.1 `company_jobs`
* **วัตถุประสงค์:** คลังตำแหน่งงานบริษัทฝั่ง Python Worker สำหรับใช้เปรียบเทียบและแนะนำตำแหน่งงานอื่นที่เหมาะสมให้ผู้สมัคร (`POST /api/ai/recommend-jobs`) โดยซิงก์คู่ขนานกับ `job_criteria`
* **ไฟล์อ้างอิง:** `apps/api/app/services/jobs/company_catalog.py`
* **ดัชนี (Indexes):** `idx_company_jobs_title` บน `job_title COLLATE NOCASE`

| ชื่อคอลัมน์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `TEXT` | **PK** | `NOT NULL` | รหัสตำแหน่งงาน (ตรงกับ `job_criteria.profileId`) |
| `uat_job_id` | `TEXT` | — | `NOT NULL DEFAULT ''` | รหัสอ้างอิงตำแหน่งงานบน UAT |
| `job_title` | `TEXT` | **IDX** | `NOT NULL` | ชื่อตำแหน่งงาน (ค้นหาแบบไม่สนตัวพิมพ์เล็ก-ใหญ่) |
| `category` | `TEXT` | — | `NOT NULL DEFAULT 'อื่นๆ'` | หมวดหมู่งาน |
| `hard_skills_json` | `TEXT (JSON)` | — | `NOT NULL` | รายการทักษะเฉพาะทางในรูปแบบ JSON Array |
| `must_have_json` | `TEXT (JSON)` | — | `NOT NULL` | รายการทักษะหลักที่ต้องมีในรูปแบบ JSON Array |
| `soft_skills_json` | `TEXT (JSON)` | — | `NOT NULL` | รายการ Soft Skills ในรูปแบบ JSON Array |
| `min_experience_years` | `REAL` | — | `NOT NULL DEFAULT 0` | จำนวนปีประสบการณ์ขั้นต่ำ |
| `categories_json` | `TEXT (JSON)` | — | `NOT NULL DEFAULT '[]'` | หมวดหมู่ย่อยในรูปแบบ JSON Array |
| `full_score` | `REAL` | — | `NOT NULL DEFAULT 10` | คะแนนเต็มอ้างอิงของตำแหน่งงานนั้น |
| `source` | `TEXT` | — | `NOT NULL DEFAULT 'uat'` | แหล่งที่มา (`uat` หรือ `custom`) |
| `is_custom` | `INTEGER` | — | `NOT NULL DEFAULT 0` | สถานะสร้างเอง (`0` = UAT, `1` = Custom) |
| `updated_at` | `TEXT` | — | `NOT NULL` | เวลาที่อัปเดตล่าสุด (ISO 8601) |

---

### 3.2 `catalog_meta` — SQLite
* **วัตถุประสงค์:** เก็บค่า Key-Value Metadata ของคลังตำแหน่งงานฝั่ง SQLite (เช่น เวลาซิงก์ล่าสุด)
* **ไฟล์อ้างอิง:** `apps/api/app/services/jobs/company_catalog.py`

| ชื่อคอลัมน์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `key` | `TEXT` | **PK** | `NOT NULL` | ชื่อคีย์ Metadata |
| `value` | `TEXT` | — | `NOT NULL` | ค่าข้อมูลที่จัดเก็บ |

---

### 3.3 `uat_recommend_cache`
* **วัตถุประสงค์:** แคชผลลัพธ์การแนะนำตำแหน่งงานที่ประมวลผลแล้วตามแฮชของเนื้อหาเรซูเม่ เพื่อลดการยิงซ้ำไปยัง UAT API
* **ไฟล์อ้างอิง:** `apps/api/app/services/jobs/company_catalog.py`

| ชื่อคอลัมน์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `resume_hash` | `TEXT` | **PK** | `NOT NULL` | ค่าแฮชของข้อความเรซูเม่ (Opaque ID) |
| `items_json` | `TEXT (JSON)` | — | `NOT NULL` | รายการตำแหน่งงานแนะนำที่จัดเก็บเป็น JSON |
| `total_catalog_jobs` | `INTEGER` | — | `NOT NULL DEFAULT 0` | จำนวนงานทั้งหมดในคลัง ณ ตอนที่แคช |
| `created_at` | `TEXT` | — | `NOT NULL` | วันและเวลาที่บันทึกแคช (ISO 8601) |

---

### 3.4 `uat_resume_job_scores`
* **วัตถุประสงค์:** เก็บคะแนนความเหมาะสมรายตำแหน่งงานที่ได้รับจาก UAT สำหรับเรซูเม่แต่ละฉบับ เพื่อใช้อ้างอิงและคำนวณเปรียบเทียบอย่างรวดเร็ว
* **ไฟล์อ้างอิง:** `apps/api/app/services/jobs/company_catalog.py`
* **ดัชนี (Indexes):** Primary Key `(resume_hash, job_id)`, `idx_uat_scores_pos` บน `(resume_hash, position_norm)`

| ชื่อคอลัมน์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `resume_hash` | `TEXT` | **PK / FK** | `NOT NULL` | แฮชของเรซูเม่ (เชื่อมกับ `uat_recommend_cache.resume_hash`) |
| `job_id` | `TEXT` | **PK** | `NOT NULL` | รหัสงานจาก UAT (อ้างอิง `company_jobs.uat_job_id`) |
| `position` | `TEXT` | — | `NOT NULL` | ชื่อตำแหน่งงานต้นฉบับ |
| `position_norm` | `TEXT` | **IDX** | `NOT NULL` | ชื่อตำแหน่งงานที่ Normalize แล้วสำหรับค้นหา |
| `final_score` | `REAL` | — | `NOT NULL` | คะแนนสุทธิที่คำนวณได้ |
| `total_score` | `REAL` | — | `NOT NULL DEFAULT 0` | คะแนนรวมดิบที่ได้ |
| `full_score` | `REAL` | — | `NOT NULL DEFAULT 10` | คะแนนเต็มของตำแหน่งนั้น |
| `score_details_json` | `TEXT (JSON)` | — | `NOT NULL DEFAULT '{}'` | รายละเอียดคะแนนแยกตามหมวดในรูปแบบ JSON |
| `created_at` | `TEXT` | — | `NOT NULL` | วันและเวลาที่บันทึกคะแนน (ISO 8601) |

---

### 3.5 `scan_records` (SQLite — FastAPI Fallback / Test Store)
* **วัตถุประสงค์:** ตารางจัดเก็บประวัติการสแกนฝั่ง FastAPI (`history_store.py`) ใช้สำหรับรัน Standalone API และชุดทดสอบ Python (ในระบบ Hybrid จริง Gateway จะบันทึกประวัติหลักลงใน MongoDB `scans`)
* **ไฟล์อ้างอิง:** `apps/api/app/services/history_store.py`
* **ดัชนี (Indexes):** `idx_scan_records_created_at` บน `created_at DESC`

| ชื่อคอลัมน์ | ชนิดข้อมูล | Key / Index | ค่าเริ่มต้น / ข้อจำกัด | คำอธิบาย |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `TEXT` | **PK** | `NOT NULL` | รหัสระเบียน (UUID String) |
| `candidate_name` | `TEXT` | — | `NOT NULL` | ชื่อผู้สมัคร |
| `email` | `TEXT` | — | `NOT NULL` | อีเมลผู้สมัคร |
| `job_title` | `TEXT` | — | `NOT NULL` | ชื่อตำแหน่งงานที่ประเมิน |
| `filename` | `TEXT` | — | `NOT NULL` | ชื่อไฟล์เรซูเม่ |
| `score` | `INTEGER` | — | `NOT NULL` | คะแนนรวมความเหมาะสม |
| `ats_passed` | `INTEGER` | — | `NOT NULL` | ผลตรวจ ATS (`0` = ไม่ผ่าน, `1` = ผ่าน) |
| `status` | `TEXT` | — | `NOT NULL DEFAULT 'new'` | สถานะผู้สมัคร (`new`, `shortlisted`, `interview`, `rejected`) |
| `notes` | `TEXT` | — | `NOT NULL DEFAULT ''` | โน้ตเพิ่มเติมจากผู้ใช้งาน |
| `report_json` | `TEXT (JSON)` | — | `NOT NULL` | รายงานผลสแกนฉบับเต็มในรูปแบบ JSON String |
| `created_at` | `TEXT` | **IDX** | `NOT NULL` | วันและเวลาที่บันทึก (ISO 8601) |

---

## 4. สรุปความสัมพันธ์ระหว่างตาราง (Entity Relationships)

| ตารางต้นทาง | ตารางปลายทาง | ประเภทความสัมพันธ์ | รูปแบบการเชื่อมโยง |
| :--- | :--- | :---: | :--- |
| `scans` | `interviewScorecard` | **1 : 0..50** | **Embedded Subdocument** — ฝังอาร์เรย์ของคะแนนสัมภาษณ์ไว้ในเอกสาร `scans` โดยตรง |
| `job_criteria` | `scans` | **1 : 0..N** | **Logical Reference** — เชื่อมโยงเชิงตรรกะผ่านชื่อตำแหน่ง (`jobTitle` ↔ `job_title`) |
| `job_criteria` | `company_jobs` | **1 : 1** | **Sync Mirror** — ซิงก์ข้อมูลเกณฑ์ตำแหน่งงานระหว่าง MongoDB และ SQLite ผ่าน `profileId` ↔ `id` |
| `uat_recommend_cache` | `uat_resume_job_scores` | **1 : 0..N** | **Direct Key** — เชื่อมโยงคะแนนรายตำแหน่งของเรซูเม่ผ่าน `resume_hash` |
| `company_jobs` | `uat_resume_job_scores` | **1 : 0..N** | **Logical Reference** — อ้างอิงรหัสตำแหน่งงานบน UAT ผ่าน `uat_job_id` ↔ `job_id` |

---

## 5. การเชื่อมต่อ API ภายนอก (External Job Scoring AI API — UAT Only)

ระบบหลักเชื่อมต่อกับ **Job Scoring AI** เฉพาะสภาพแวดล้อม **UAT** (`https://unicorn.manageai.co.th/job-score`) ผ่าน [job_score_client.py](file:///c:/Users/celle/Documents/GitHub/Scan-resume/apps/api/app/services/jobs/job_score_client.py) โดยใช้งานจริง **3 เส้นทาง** จากทั้งหมด 7 เส้นทางในเอกสาร:

### 5.1 API ที่ระบบหลักใช้งานจริง (3 เส้นทาง)

| ลำดับในเอกสาร | Method & Endpoint | ฟังก์ชันในระบบ | หน้าที่และตารางที่เกี่ยวข้อง |
| :---: | :--- | :--- | :--- |
| **1** | `POST /api/v1/extraction` | `extract_jd_entities_uat()` | สกัดตำแหน่งงานและค่าน้ำหนักเกณฑ์จากข้อความ Job Description |
| **3** | `POST /api/v1/scoring-all` | `fetch_all_uat_jobs_readonly()` | ดึงรายการตำแหน่งงานทั้งหมดจากคลัง UAT แบบ Read-only มาซิงก์ลง `job_criteria`, `company_jobs` และ `catalog_meta` |
| **5** | `POST /api/v1/ocr` | `ocr_image_uat()` | อ่านข้อความจากไฟล์รูปภาพและ PDF แบบสแกนภาพ (เรียกผ่าน `ocr.py`) |

### 5.2 API ที่ระบบหลักไม่ได้ใช้งาน (4 เส้นทาง)

| ลำดับในเอกสาร | Method & Endpoint | เหตุผล / นโยบายความปลอดภัย |
| :---: | :--- | :--- |
| **2** | `POST /api/v1/job/{insert\|update\|delete}` | **ไม่ใช้งาน (ถูกบล็อกในโค้ด)** — ระบบทำงานแบบ Read-only เพื่อไม่ให้แก้ไขข้อมูลตำแหน่งงานบน UAT |
| **4** | `POST /api/v1/scoring-ocr` | ไม่ใช้งาน — ระบบแยกเรียก `/api/v1/ocr` เพื่อดึงข้อความก่อน แล้วคำนวณคะแนนและวิเคราะห์ ATS ภายในระบบ |
| **6** | `POST /api/v1/job/candidates` | ไม่ใช้งาน |
| **7** | `POST /api/v1/scoring-by-job` | ไม่ใช้งาน |


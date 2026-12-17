# iScan — AI Resume Scanner & ATS Optimizer

ระบบสแกนเรซูเม่ วิเคราะห์ความเหมาะสมกับตำแหน่งงาน ดึงรูปผู้สมัครอัตโนมัติ และออกรายงาน PDF

## ระบบทำงานยังไง

```text
เบราว์เซอร์ ──► web-vue2 (:3000) ──► gateway (:4000) ──► api (:8000)
                 หน้าเว็บ              ประวัติ + เกณฑ์        อ่านเรซูเม่ + ให้คะแนน
                                       เก็บใน MongoDB
```

Gateway จัดการประวัติการสแกนกับเกณฑ์เอง ส่วนคำขออื่นส่งต่อให้ API

## โครงสร้างไฟล์

```text
Scan-resume/
├── apps/
│   ├── web-vue2/               หน้าเว็บ (Vue 2 + Vuetify + Vite)
│   │   └── src/
│   │       ├── views/          หน้าหลัก: สแกน / ประวัติ / ตั้งค่าเกณฑ์
│   │       ├── components/     scanner/ = ผลสแกน, ui/ = ชิ้นส่วนที่ใช้ซ้ำ
│   │       ├── store/          state กลางและขั้นตอนการสแกน (Vuex)
│   │       ├── services/       เรียก API
│   │       ├── utils/          ฟังก์ชันช่วย
│   │       └── styles/         CSS รวม
│   │
│   ├── gateway/                API Gateway (Express + MongoDB)
│   │   ├── src/                routes/ models/ utils/
│   │   └── tests/
│   │
│   └── api/                    อ่านและวิเคราะห์เรซูเม่ (Python FastAPI)
│       ├── app/
│       │   ├── routers/        รับคำขอ (เริ่มอ่านที่ scan.py)
│       │   ├── schemas/        รูปแบบข้อมูลเข้า-ออก
│       │   ├── core/           ค่าตั้งต้นจาก .env
│       │   └── services/       งานหลักทั้งหมด (ดูตารางด้านล่าง)
│       ├── scripts/            ดาวน์โหลดโมเดล OCR
│       └── tests/
│
├── scripts/dev-all.mjs         เปิดทั้ง 3 ส่วนด้วยคำสั่งเดียว
└── test_resumes/               เรซูเม่ตัวอย่างสำหรับลองสแกน
```

## อยากแก้เรื่องนี้ ไปที่ไหน

ไฟล์ใน `apps/api/app/services/` แบ่งตามลำดับการทำงาน

| โฟลเดอร์ | หน้าที่ | ไฟล์ |
|---|---|---|
| `reading/` | ไฟล์ → ข้อความและรูป | `file_validator` ตรวจไฟล์, `pdf_parser` อ่าน PDF / DOCX / รูป, `ocr` เลือกตัวอ่านและเตรียมภาพ, `ocr_ppocr` OCR หลัก, `ocr_vlm` OCR ด้วย AI (ตัวเลือกเสริม), `photo_extractor` ตัดรูปผู้สมัคร |
| `extraction/` | ข้อความ → ข้อมูลแต่ละช่อง | `section_parser` ชื่อ อีเมล เบอร์ และแบ่งหัวข้อ, `application_form` ใบสมัคร |
| `scoring/` | ข้อมูล → คะแนน | `ats_scorer` จับคู่ทักษะ, `scan_scorer` คะแนนรวม, `hr_analyzer` ประสบการณ์ การศึกษา ข้อสรุปให้ HR, `llm_client` คำวิจารณ์เรซูเม่ |
| `jobs/` | ตำแหน่งงาน | `company_catalog` รายการตำแหน่ง, `job_recommender` แนะนำงาน, `job_score_client` เชื่อม API คะแนนภายนอก |
| `history_store.py` | ประวัติการสแกนฝั่ง API (SQLite) | |

## ติดตั้งครั้งแรก

ต้องมี Node.js, Python 3.12 ขึ้นไป และ MongoDB ที่รันอยู่ที่ `mongodb://127.0.0.1:27017`

**1. API**

```bash
cd apps/api
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/download_ocr_models.py
python scripts/download_tessdata.py
```

**2. Gateway และหน้าเว็บ** (รันจากโฟลเดอร์บนสุด)

```bash
npm --prefix apps/gateway install
npm --prefix apps/web-vue2 install
```

**3. ค่าตั้งต้น** แต่ละส่วนอ่าน `.env` ของตัวเอง ถ้าไม่สร้างจะใช้ค่าเริ่มต้น

| คัดลอกจาก | เป็น |
|---|---|
| `apps/api/.env.example` | `apps/api/.env` |
| `apps/gateway/.env.example` | `apps/gateway/.env` |

ห้าม commit ไฟล์ `.env`

## รัน

```bash
npm run dev
```

- หน้าเว็บ: http://127.0.0.1:3000
- Gateway: http://127.0.0.1:4000
- เอกสาร API: http://127.0.0.1:8000/docs

## เทส

```bash
cd apps/api && .venv\Scripts\python -m pytest     # API
npm run test:gateway                              # Gateway
npm run build:vue2                                # เช็คว่าหน้าเว็บ build ผ่าน
```

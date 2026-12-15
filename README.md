# iScan — AI Resume Scanner & ATS Optimizer

ระบบสแกนเรซูเม่ วิเคราะห์ความเหมาะสมกับตำแหน่งงาน ดึงรูปผู้สมัครอัตโนมัติ และออกรายงาน PDF

## Project Structure

```text
Scan-resume/
├── apps/
│   ├── web-vue2/     # Vue 2 + Vuetify 2 + Tailwind + Vite (Frontend :3000)
│   ├── gateway/      # Express + Mongoose MongoDB (API Gateway :4000)
│   └── api/          # Python FastAPI (OCR / PDF / Photo Extraction / AI Worker :8000)
│       └── data/     # Local SQLite company catalog & scan store (gitignored)
├── scripts/
│   └── dev-all.mjs   # Single-command dev runner for all 3 services
├── package.json
└── .env.example
```

## Quick Start

### 1. Environment Variables
Copy `.env.example` to `.env` and fill in your keys (and ensure MongoDB is running on `mongodb://127.0.0.1:27017`):
```bash
cp .env.example .env
```

### 2. Run All Services (Single Command)
```bash
npm run dev
```
- **Frontend (Vue 2):** `http://127.0.0.1:3000`
- **Gateway (Express + MongoDB):** `http://127.0.0.1:4000`
- **AI / OCR Worker (FastAPI):** `http://127.0.0.1:8000/docs`

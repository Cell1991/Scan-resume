# Scan-Resume (AI Resume Scanner & ATS Optimizer)

An AI-powered Resume Scanner and ATS Optimization platform combining:
- **ATS & Keyword Matching** (Jobscan-style Hard/Soft skills gap & % Match Score)
- **Real-time Editor & JD Import** (Teal-style live scoring & editing)
- **Action Verbs & Impact Analysis** (Resume Worded-style bullet optimization)
- **HR Persona Critique & Grading** (Resume Captain-style pass/fail & HR feedback)

## Project Structure

```text
Scan-resume/
├── apps/
│   ├── web/          # Next.js (App Router + TypeScript + Tailwind CSS)
│   ├── api/          # Python FastAPI (PDF/DOCX Parsing + ATS Scoring + LLM Critique)
│   └── extension/    # (Phase 2) Chrome Extension for importing JDs from job boards
├── supabase/         # PostgreSQL + pgvector migrations
├── docker-compose.yml
└── .env.example
```

## Quick Start

### 1. Environment Variables
Copy `.env.example` to `.env` and fill in your keys:
```bash
cp .env.example .env
```

### 2. Run with Docker Compose
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API Docs: `http://localhost:8000/docs`

### 3. Run Manually (Development)

**Backend (`apps/api`):**
```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_ocr_models.py # PP-OCRv5 neural Thai+EN ONNX models -> apps/api/models/ocr
python scripts/download_tessdata.py   # Fallback Tesseract models -> apps/api/tessdata
uvicorn app.main:app --reload --port 8000
```

**Frontend (`apps/web`):**
```bash
cd apps/web
npm install
npm run dev
```

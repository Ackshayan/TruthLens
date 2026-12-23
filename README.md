# TruthLens

**AI-Generated Report Auditability System** — claim-level multimodal verification for Finance & Business PDF reports.

TruthLens extracts atomic factual claims from **text**, **tables**, and **embedded charts/visuals** inside a single PDF report, records upstream extraction uncertainty (OCR / chart-parsing quality), and prepares every claim for dual verification (internal cross-modal consistency + external retrieval-grounded verification via a multi-LLM verifier panel).

---

## Project Structure

```text
TruthLens/
├── backend/                  # Python (FastAPI) API & multimodal ingestion pipeline
│   ├── app/
│   │   ├── api/routes/       # REST endpoints (/api/health, /api/reports/*)
│   │   ├── claims/           # Unified atomic claim extractor (Gemini + deterministic fallback)
│   │   ├── ingestion/        # PDF parser (PyMuPDF + pdfplumber) & Chart OCR/Vision (RapidOCR + Gemini)
│   │   ├── models/           # Pydantic schemas
│   │   ├── storage/          # Local JSON report repository
│   │   ├── config.py         # Environment-backed settings
│   │   └── main.py           # FastAPI application entrypoint
│   ├── sample_data/          # Generated sample multimodal finance report PDF
│   ├── tests/                # Sample PDF generator & pytest suite
│   ├── .env.example
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/                 # Next.js (App Router, TypeScript, Tailwind CSS) UI
│   ├── src/
│   │   ├── app/              # Main page & layout
│   │   ├── components/       # Header, Uploader, Summary, Claim Explorer, Extracted Assets
│   │   ├── lib/              # Typed API client
│   │   └── types/            # TypeScript interfaces matching backend schemas
│   └── .env.example
├── benchmark/                # Evaluation benchmark suite (Phase 4)
└── README.md
```

---

## Roadmap

- [x] **Phase 1 — Scaffold & Multimodal PDF Ingestion**: FastAPI + Next.js setup, PDF text/table/chart extraction with bounding boxes, RapidOCR + Gemini Vision chart parsing with extraction certainty, and unified atomic claim extraction.
- [ ] **Phase 2 — External Retrieval, 3-LLM Verifier Panel & Confidence Engine**
- [ ] **Phase 3 — Internal Cross-Modal Consistency & Full Audit Dashboard**
- [ ] **Phase 4 — Finance Evaluation Benchmark & IPD Polish**

---

## Getting Started

### 1. Backend (Python 3.12 + FastAPI)

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
copy backend\.env.example backend\.env   # Optional: add GEMINI_API_KEY
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
```

> **Note:** Without `GEMINI_API_KEY`, TruthLens runs cleanly in deterministic local mode using **RapidOCR** for chart text extraction and heuristic claim synthesis. Adding `GEMINI_API_KEY` enables **Gemini Vision** chart-to-table parsing and LLM-based atomic claim extraction.

Run tests:

```powershell
backend\.venv\Scripts\pytest.exe backend\tests
```

### 2. Frontend (Next.js)

```powershell
cd frontend
copy .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000` and click **Try Sample Finance PDF** or upload your own PDF report.

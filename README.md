# TruthLens

**AI-Generated Report Auditability System** — claim-level multimodal verification for Finance & Business PDF reports.

TruthLens extracts atomic factual claims from **text**, **tables**, and **embedded charts/visuals** inside a single PDF report, records upstream extraction uncertainty (OCR / chart-parsing quality), retrieves external financial evidence, evaluates every claim with a **3-LLM verifier panel** (Gemini, OpenAI, DeepSeek), and propagates extraction certainty + panel consensus into a **calibrated confidence score**.

---

## Project Structure

```text
TruthLens/
├── backend/                  # Python (FastAPI) API, ingestion, & verification pipeline
│   ├── app/
│   │   ├── api/routes/       # REST endpoints (/api/health, /api/reports/*, /verify)
│   │   ├── claims/           # Unified atomic claim extractor (Gemini + deterministic fallback)
│   │   ├── ingestion/        # PDF parser (PyMuPDF + pdfplumber) & Chart OCR/Vision (RapidOCR + Gemini)
│   │   ├── verification/     # Phase 2: External retriever, 3-LLM verifier panel, confidence engine
│   │   ├── models/           # Pydantic schemas
│   │   ├── storage/          # Local JSON report repository
│   │   ├── config.py         # Environment-backed settings
│   │   └── main.py           # FastAPI application entrypoint
│   ├── sample_data/          # Generated sample multimodal finance report PDF
│   ├── tests/                # Sample PDF generator & Phase 1/2 pytest suites
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/                 # Next.js (App Router, TypeScript, Tailwind CSS) UI
│   └── src/
│       ├── app/              # Main page & layout
│       ├── components/       # Header, Uploader, Summary, Claim Explorer, Extracted Assets
│       ├── lib/              # Typed API client
│       └── types/            # TypeScript interfaces matching backend schemas
├── benchmark/                # Evaluation benchmark suite (Phase 4)
├── start.ps1                 # Windows PowerShell launcher for backend + frontend
└── README.md
```

---

## Roadmap

- [x] **Phase 1 — Scaffold & Multimodal PDF Ingestion**: FastAPI + Next.js setup, PDF text/table/chart extraction with bounding boxes, RapidOCR + Gemini Vision chart parsing with extraction certainty, and unified atomic claim extraction.
- [x] **Phase 2 — External Retrieval, 3-LLM Verifier Panel & Confidence Engine**: Multi-source async evidence retrieval (Tavily, SEC EDGAR, Wikipedia, DuckDuckGo) with numeric alignment, concurrent 3-LLM verification panel (Gemini, OpenAI, DeepSeek) with honest unconfigured/error seat reporting, uncertainty-propagating calibrated confidence engine, `POST /api/reports/{id}/verify` + single-claim endpoints, and interactive audit trail UI.
- [ ] **Phase 3 — Internal Cross-Modal Consistency & Full Audit Dashboard**
- [ ] **Phase 4 — Finance Evaluation Benchmark & IPD Polish**

---

## Getting Started

### Quick Launch (Windows PowerShell)

```powershell
.\start.ps1
```

### Manual Setup

#### 1. Backend (Python 3.12 + FastAPI)

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
copy .env.example backend\.env   # Optional: add GEMINI_API_KEY, OPENAI_API_KEY, DEEPSEEK_API_KEY, TAVILY_API_KEY
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
```

> **Note:** Configure any subset (0–3) of `GEMINI_API_KEY`, `OPENAI_API_KEY`, and `DEEPSEEK_API_KEY` in `backend/.env`. Unconfigured verifier seats are reported explicitly as unconfigured (never faked); when zero LLM keys are set, Phase 2 runs in transparent evidence-only mode with capped confidence. Adding `TAVILY_API_KEY` adds web search alongside free SEC EDGAR, Wikipedia, and DuckDuckGo retrieval.

Run tests:

```powershell
backend\.venv\Scripts\pytest.exe backend\tests
```

#### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`, ingest a PDF (or click **Try Sample Finance PDF**), and click **Run Phase 2 Verification**.

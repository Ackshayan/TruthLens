# TruthLens

**AI-Generated Report Auditability System** — claim-level multimodal verification, internal cross-modal consistency auditing, and calibrated evaluation benchmarking for Finance & Business PDF reports.

TruthLens extracts atomic factual claims from **text**, **tables**, and **embedded charts/visuals** inside a single PDF report, tracks upstream extraction uncertainty (OCR / chart-parsing quality), detects internal cross-modal contradictions and Q1–Q4 roll-up mismatches, retrieves external financial evidence, evaluates claims across a **3-LLM verifier panel** (Gemini, OpenAI, DeepSeek), and propagates extraction certainty + panel consensus into a **calibrated confidence score**.

---

## Project Structure

```text
TruthLens/
├── backend/                  # Python (FastAPI) API, ingestion, consistency, verification & benchmark
│   ├── app/
│   │   ├── api/routes/       # REST endpoints (/api/health, /api/reports/*, /api/benchmark/*)
│   │   ├── benchmark/        # Phase 4: Finance multimodal evaluation engine (F1, Brier, ECE)
│   │   ├── claims/           # Unified atomic claim extractor (Gemini + deterministic fallback)
│   │   ├── consistency/      # Phase 3: Cross-modal consistency & quarterly roll-up checker
│   │   ├── ingestion/        # PDF parser (PyMuPDF + pdfplumber) & Chart OCR/Vision (RapidOCR + Gemini)
│   │   ├── verification/     # Phase 2: External retriever, 3-LLM verifier panel, confidence engine
│   │   ├── models/           # Pydantic schemas
│   │   ├── storage/          # Local JSON report repository
│   │   ├── config.py         # Environment-backed settings
│   │   └── main.py           # FastAPI application entrypoint (v1.0.0)
│   ├── sample_data/          # Generated sample multimodal finance report PDF
│   ├── tests/                # Sample PDF generator & Phase 1–4 pytest suites
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/                 # Next.js (App Router, TypeScript, Tailwind CSS) UI
│   └── src/
│       ├── app/              # Main workspace (Report Auditor & Evaluation Benchmark)
│       ├── components/       # Header, Uploader, Summary, Cross-Modal Audit, Claim Explorer, Benchmark, Assets
│       ├── lib/              # Typed API client
│       └── types/            # TypeScript interfaces matching backend schemas
├── benchmark/                # Curated finance evaluation dataset & standalone CLI runner
│   ├── dataset.json          # 6 multimodal audit cases + 6 confidence calibration scenarios
│   └── run_benchmark.py      # Standalone CLI benchmark runner
├── start.ps1                 # Windows PowerShell launcher for backend + frontend
└── README.md
```

---

## Roadmap

- [x] **Phase 1 — Scaffold & Multimodal PDF Ingestion**: FastAPI + Next.js setup, PDF text/table/chart extraction with bounding boxes, RapidOCR + Gemini Vision chart parsing with extraction certainty, and unified atomic claim extraction.
- [x] **Phase 2 — External Retrieval, 3-LLM Verifier Panel & Confidence Engine**: Multi-source async evidence retrieval (Tavily, SEC EDGAR, Wikipedia, DuckDuckGo) with numeric alignment, concurrent 3-LLM verification panel (Gemini, OpenAI, DeepSeek) with honest unconfigured/error seat reporting, uncertainty-propagating calibrated confidence engine, `POST /api/reports/{id}/verify` + single-claim endpoints, and interactive audit trail UI.
- [x] **Phase 3 — Internal Cross-Modal Consistency & Full Audit Dashboard**: Automatic cross-modal conflict detection across text, tables, and charts (catching the sample PDF's Q4 `$195M` vs `$190M` mismatch), Q1–Q4 fiscal roll-up arithmetic verification, OCR-artifact uncertainty advisories, `POST /api/reports/{id}/consistency` & `/audit` endpoints, dual-audit synthesis dashboard, and JSON audit dossier export.
- [x] **Phase 4 — Finance Evaluation Benchmark & IPD Polish**: Curated 12-scenario finance multimodal benchmark (`benchmark/dataset.json`), evaluator computing Conflict Precision/Recall/F1, False Positive Rate, Roll-Up Accuracy, OCR Artifact Recall, Brier Score, Expected Calibration Error (ECE), and Low-OCR Confidence Dampening, standalone CLI runner (`benchmark/run_benchmark.py`), `/api/benchmark/*` routes, and interactive **Evaluation Benchmark** dashboard view.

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

> **Note:** Configure any subset (0–3) of `GEMINI_API_KEY`, `OPENAI_API_KEY`, and `DEEPSEEK_API_KEY` in `backend/.env`. Unconfigured verifier seats are reported explicitly (never faked); when zero LLM keys are set, Phase 2 runs in transparent evidence-only mode with capped confidence. Adding `TAVILY_API_KEY` adds web search alongside free SEC EDGAR, Wikipedia, and DuckDuckGo retrieval.

#### 2. Run Full Test Suite & Benchmark CLI

```powershell
backend\.venv\Scripts\pytest.exe backend\tests
backend\.venv\Scripts\python.exe benchmark\run_benchmark.py
```

#### 3. Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` to audit PDF reports or switch to the **Evaluation Benchmark** tab.

---

## Key API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service status, active 3-LLM seats, retrieval sources, and phase capabilities |
| `POST` | `/api/reports/ingest` | Upload & parse a PDF into text, tables, charts, atomic claims, and cross-modal consistency |
| `POST` | `/api/reports/ingest-sample` | Ingest the built-in Acme FY2025 multimodal sample report |
| `GET` | `/api/reports` | List all stored reports with claim, conflict, and verification summaries |
| `GET` | `/api/reports/{report_id}` | Fetch full audit payload for a report |
| `POST` | `/api/reports/{report_id}/consistency` | Re-run internal cross-modal consistency and Q1–Q4 roll-up checks |
| `POST` | `/api/reports/{report_id}/verify` | Run external retrieval + 3-LLM panel verification + confidence calibration |
| `POST` | `/api/reports/{report_id}/claims/{claim_id}/verify` | Verify or re-verify a single atomic claim |
| `POST` | `/api/reports/{report_id}/audit` | Run full dual audit (internal cross-modal + external 3-LLM verification) |
| `GET` | `/api/benchmark/cases` | List benchmark dataset metadata and cases |
| `POST` | `/api/benchmark/run` | Execute the Finance Evaluation Benchmark suite and cache results |
| `GET` | `/api/benchmark/latest` | Retrieve the latest cached benchmark run |

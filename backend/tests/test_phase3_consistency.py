from pathlib import Path

from fastapi.testclient import TestClient

from app.consistency.checker import check_claims_consistency
from app.main import app
from app.models.schemas import AtomicClaim
from tests.generate_sample_pdf import build_sample_finance_pdf

client = TestClient(app)


def _claim(
    cid: str,
    modality: str,
    text: str,
    metric: str | None = None,
    value: str | None = None,
    unit: str | None = None,
    period: str | None = None,
    conf: float = 0.95,
) -> AtomicClaim:
    return AtomicClaim(
        claim_id=cid,
        report_id="rpt_con",
        claim_text=text,
        modality=modality,  # type: ignore[arg-type]
        source_element_id=f"{modality[:3]}_p1_1",
        page_number=1,
        entity="Acme Corp",
        metric=metric,
        value=value,
        unit=unit,
        period=period,
        extraction_confidence=conf,
        extraction_method="deterministic_fallback",
    )


def test_health_reports_phase3():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["phase"] >= 3
    assert body["capabilities"]["cross_modal_consistency"] is True


def test_cross_modal_conflict_and_rollup_detection():
    claims = [
        _claim(
            "clm_001",
            "text",
            "Acme Corp reported total FY2025 revenue of $615 million, representing year-over-year growth of 18.2%.",
            metric="Revenue",
            value="$615",
            unit="million",
            period="FY2025",
            conf=0.95,
        ),
        _claim(
            "clm_002",
            "text",
            "Operating margin expanded to 24.5% in Q4 2025 driven by cloud subscriptions.",
            metric="Operating Margin",
            value="24.5%",
            unit="%",
            period="Q4 2025",
            conf=0.95,
        ),
        _claim(
            "clm_003",
            "text",
            "Management stated that Q4 2025 revenue reached $195 million following strong renewals.",
            metric="Revenue",
            value="$195",
            unit="million",
            period="Q4 2025",
            conf=0.95,
        ),
        _claim("clm_004", "table", "In table on page 1, Q1 2025 Revenue was 120 ($M).", "Revenue", "120", "$M", "Q1 2025", 0.98),
        _claim("clm_005", "table", "In table on page 1, Q2 2025 Revenue was 145 ($M).", "Revenue", "145", "$M", "Q2 2025", 0.98),
        _claim("clm_006", "table", "In table on page 1, Q3 2025 Revenue was 160 ($M).", "Revenue", "160", "$M", "Q3 2025", 0.98),
        _claim("clm_007", "table", "In table on page 1, Q4 2025 Revenue was 190 ($M).", "Revenue", "190", "$M", "Q4 2025", 0.98),
        _claim("clm_008", "table", "In table on page 1, Q4 2025 Operating Margin was 24.5%.", "Operating Margin", "24.5%", "%", "Q4 2025", 0.98),
        _claim("clm_009", "chart", "Chart 'Acme Quarterly Revenue FY2025 ($M)' indicates Q4 2025: 190 $M.", "Acme Quarterly Revenue FY2025 ($M)", "190", "$M", "Q4 2025", 0.82),
    ]

    findings, summary = check_claims_consistency(claims)
    assert summary.total_findings > 0
    assert summary.contradiction_count >= 2  # Text $195M vs Table $190M AND Text $195M vs Chart $190M
    assert "clm_003" in summary.flagged_claim_ids

    # Operating margin 24.5% match
    margin_matches = [
        f for f in findings if f.metric == "Operating Margin" and f.status == "consistent"
    ]
    assert len(margin_matches) == 1

    # Quarterly roll-up: 120 + 145 + 160 + 190 = 615 matching FY2025 $615M
    rollup_matches = [f for f in findings if f.check_type == "quarterly_rollup_match"]
    assert len(rollup_matches) == 1
    assert rollup_matches[0].expected_value == 615.0
    assert rollup_matches[0].observed_value == 615.0


def test_rollup_conflict_and_low_ocr_artifact_flag():
    claims = [
        _claim("clm_001", "text", "Acme Corp reported FY2025 revenue of $650 million.", "Revenue", "$650", "million", "FY2025", 0.96),
        _claim("clm_002", "table", "Q1 2025 Revenue was 120 ($M).", "Revenue", "120", "$M", "Q1 2025", 0.98),
        _claim("clm_003", "table", "Q2 2025 Revenue was 145 ($M).", "Revenue", "145", "$M", "Q2 2025", 0.98),
        _claim("clm_004", "table", "Q3 2025 Revenue was 160 ($M).", "Revenue", "160", "$M", "Q3 2025", 0.98),
        _claim("clm_005", "table", "Q4 2025 Revenue was 190 ($M).", "Revenue", "190", "$M", "Q4 2025", 0.98),
        _claim("clm_006", "chart", "Chart Revenue FY2025 ($M) indicates Q4 2025: 170 $M.", "Revenue ($M)", "170", "$M", "Q4 2025", 0.52),
    ]

    findings, summary = check_claims_consistency(claims)
    rollup_conflicts = [f for f in findings if f.check_type == "quarterly_rollup_conflict"]
    assert len(rollup_conflicts) == 1
    assert rollup_conflicts[0].expected_value == 615.0
    assert rollup_conflicts[0].observed_value == 650.0

    ocr_flagged = [f for f in findings if f.possible_ocr_artifact]
    assert len(ocr_flagged) >= 1
    assert summary.contradiction_count >= 2


def test_sample_pdf_ingestion_and_full_audit_endpoint(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()

    sample_pdf = tmp_path / "acme_phase3_sample.pdf"
    build_sample_finance_pdf(sample_pdf)

    with sample_pdf.open("rb") as f:
        ingest_resp = client.post(
            "/api/reports/ingest",
            files={"file": ("acme_phase3_sample.pdf", f, "application/pdf")},
        )
    assert ingest_resp.status_code == 200, ingest_resp.text
    report = ingest_resp.json()
    report_id = report["report_id"]

    # Consistency runs automatically on ingestion and catches the intentional Q4 $195M vs $190M mismatch
    assert report["consistency_summary"] is not None
    assert report["consistency_summary"]["contradiction_count"] >= 1
    assert len(report["consistency_findings"]) >= 2

    # On-demand consistency re-check endpoint
    con_resp = client.post(f"/api/reports/{report_id}/consistency")
    assert con_resp.status_code == 200
    assert con_resp.json()["consistency_summary"]["contradiction_count"] >= 1

    # Full dual audit endpoint (Phase 3 consistency + Phase 2 verification)
    audit_resp = client.post(
        f"/api/reports/{report_id}/audit",
        json={"max_claims": 10, "enable_external_retrieval": False},
    )
    assert audit_resp.status_code == 200, audit_resp.text
    audited = audit_resp.json()
    assert audited["consistency_summary"]["contradiction_count"] >= 1
    assert audited["verification_summary"]["total_claims_verified"] == min(10, len(report["claims"]))

    # Report list summary exposes consistency_score and contradiction_count
    list_resp = client.get("/api/reports")
    assert list_resp.status_code == 200
    entry = next(item for item in list_resp.json() if item["report_id"] == report_id)
    assert entry["contradiction_count"] >= 1
    assert entry["consistency_score"] is not None

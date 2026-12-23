import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import AtomicClaim, EvidenceItem, VerifierVote
from app.verification.confidence import aggregate_verification
from app.verification.panel import run_verifier_panel
from app.verification.retriever import (
    assess_numeric_match,
    build_retrieval_query,
    sanitize_http_url,
)
from tests.generate_sample_pdf import build_sample_finance_pdf

client = TestClient(app)


def _sample_claim(extraction_confidence: float = 0.95) -> AtomicClaim:
    return AtomicClaim(
        claim_id="clm_001",
        report_id="rpt_test",
        claim_text="Acme Corp reported total FY2025 revenue of $615 million.",
        modality="text",
        source_element_id="txt_p1_1",
        page_number=1,
        entity="Acme Corp",
        metric="Revenue",
        value="$615",
        unit="million",
        period="FY2025",
        extraction_confidence=extraction_confidence,
        extraction_method="deterministic_fallback",
    )


def _sample_evidence(numeric_match: str = "exact", authority: float = 0.95) -> list[EvidenceItem]:
    return [
        EvidenceItem(
            evidence_id="ev_clm_001_1",
            source_type="sec_edgar",
            title="Acme Corp — Form 10-K FY2025",
            url="https://www.sec.gov/Archives/edgar/data/12345/0001/",
            domain="sec.gov",
            snippet="Acme Corp reported FY2025 total revenue of $615 million.",
            published_date="2026-02-15",
            authority_score=authority,
            relevance_score=0.92,
            numeric_match=numeric_match,  # type: ignore[arg-type]
        ),
        EvidenceItem(
            evidence_id="ev_clm_001_2",
            source_type="tavily",
            title="Acme FY2025 Earnings Release",
            url="https://www.reuters.com/business/acme-fy2025",
            domain="reuters.com",
            snippet="Full-year revenue for Acme Corp reached $615M in FY2025.",
            published_date="2026-02-16",
            authority_score=0.85,
            relevance_score=0.88,
            numeric_match=numeric_match,  # type: ignore[arg-type]
        ),
    ]


def test_health_reports_phase2_capabilities():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["phase"] == 2
    caps = body["capabilities"]
    assert "active_verifier_providers" in caps
    assert "retrieval_sources" in caps
    assert "sec_edgar" in caps["retrieval_sources"]


def test_url_sanitization_and_numeric_alignment():
    assert sanitize_http_url("https://www.sec.gov/edgar") == "https://www.sec.gov/edgar"
    assert sanitize_http_url("javascript:alert(1)") == ""
    assert sanitize_http_url("data:text/html,<script>alert(1)</script>") == ""
    assert sanitize_http_url("ftp://example.com/file") == ""

    claim = _sample_claim()
    query = build_retrieval_query(claim)
    assert "Acme Corp" in query and "FY2025" in query

    assert assess_numeric_match(claim, "Acme Corp FY2025 revenue totaled $615 million.") == "exact"
    assert assess_numeric_match(claim, "Acme Corp FY2025 revenue totaled $620 million.") == "close"
    assert assess_numeric_match(claim, "Acme Corp FY2025 revenue totaled $410 million.") == "mismatch"


def test_confidence_engine_unanimous_vs_split_vs_low_ocr():
    evidence = _sample_evidence()
    high_ocr_claim = _sample_claim(extraction_confidence=0.96)
    low_ocr_claim = _sample_claim(extraction_confidence=0.45)

    unanimous_votes = [
        VerifierVote(
            provider="gemini",
            model="gemini-2.5-flash",
            status="completed",
            verdict="supported",
            confidence=0.92,
            rationale="Corroborated by 10-K.",
            cited_evidence_ids=["ev_clm_001_1"],
        ),
        VerifierVote(
            provider="openai",
            model="gpt-4o-mini",
            status="completed",
            verdict="supported",
            confidence=0.90,
            rationale="Matches Reuters release.",
            cited_evidence_ids=["ev_clm_001_2"],
        ),
        VerifierVote(
            provider="deepseek",
            model="deepseek-chat",
            status="completed",
            verdict="supported",
            confidence=0.88,
            rationale="Confirmed across filings.",
            cited_evidence_ids=["ev_clm_001_1"],
        ),
    ]

    verdict, mode, high_conf = aggregate_verification(high_ocr_claim, evidence, unanimous_votes)
    assert verdict == "supported"
    assert mode == "multi_llm_panel"
    assert high_conf.panel_agreement == 1.0
    assert high_conf.reliability_tier == "high"

    # Upstream OCR uncertainty must lower calibrated confidence
    _, _, low_ocr_conf = aggregate_verification(low_ocr_claim, evidence, unanimous_votes)
    assert low_ocr_conf.calibrated_confidence < high_conf.calibrated_confidence - 0.15

    # Split supported vs contradicted tie resolves conservatively to unverifiable
    deadlock_votes = [
        VerifierVote(
            provider="gemini",
            model="gemini-2.5-flash",
            status="completed",
            verdict="supported",
            confidence=0.80,
            rationale="Matches snippet A.",
        ),
        VerifierVote(
            provider="openai",
            model="gpt-4o-mini",
            status="completed",
            verdict="contradicted",
            confidence=0.80,
            rationale="Conflicts with snippet B.",
        ),
        VerifierVote(
            provider="deepseek",
            model="deepseek-chat",
            status="unconfigured",
            error_message="DEEPSEEK_API_KEY is not configured.",
        ),
    ]
    deadlock_verdict, _, deadlock_conf = aggregate_verification(
        high_ocr_claim, evidence, deadlock_votes
    )
    assert deadlock_verdict == "unverifiable"
    assert deadlock_conf.calibrated_confidence < high_conf.calibrated_confidence


def test_confidence_engine_evidence_only_caps_confidence():
    claim = _sample_claim(extraction_confidence=0.95)
    unconfigured_votes = [
        VerifierVote(provider="gemini", model="gemini-2.5-flash", status="unconfigured"),
        VerifierVote(provider="openai", model="gpt-4o-mini", status="unconfigured"),
        VerifierVote(provider="deepseek", model="deepseek-chat", status="unconfigured"),
    ]
    verdict, mode, breakdown = aggregate_verification(
        claim, _sample_evidence(numeric_match="exact"), unconfigured_votes
    )
    assert mode == "evidence_only"
    assert verdict == "supported"
    assert breakdown.calibrated_confidence <= 0.68
    assert breakdown.panel_agreement == 0.0


def test_panel_reports_unconfigured_seats_honestly(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    votes = asyncio.run(run_verifier_panel(_sample_claim(), []))
    assert len(votes) == 3
    assert {v.provider for v in votes} == {"gemini", "openai", "deepseek"}
    assert all(v.status == "unconfigured" and v.verdict is None for v in votes)


def test_verify_report_and_single_claim_endpoints(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()

    sample_pdf = tmp_path / "acme_phase2_sample.pdf"
    build_sample_finance_pdf(sample_pdf)

    with sample_pdf.open("rb") as f:
        ingest_resp = client.post(
            "/api/reports/ingest",
            files={"file": ("acme_phase2_sample.pdf", f, "application/pdf")},
        )
    assert ingest_resp.status_code == 200
    report = ingest_resp.json()
    report_id = report["report_id"]
    first_claim_id = report["claims"][0]["claim_id"]

    # Verify single claim without network calls
    single_resp = client.post(
        f"/api/reports/{report_id}/claims/{first_claim_id}/verify",
        params={"enable_external_retrieval": False},
    )
    assert single_resp.status_code == 200, single_resp.text
    single_body = single_resp.json()
    assert len(single_body["verifications"]) == 1
    assert single_body["verifications"][0]["claim_id"] == first_claim_id
    assert len(single_body["verifications"][0]["verifier_votes"]) == 3
    assert single_body["verification_summary"]["total_claims_verified"] == 1

    # Verify full report batch without network calls
    batch_resp = client.post(
        f"/api/reports/{report_id}/verify",
        json={"max_claims": 10, "enable_external_retrieval": False},
    )
    assert batch_resp.status_code == 200, batch_resp.text
    batch_body = batch_resp.json()
    expected_count = min(10, len(report["claims"]))
    assert len(batch_body["verifications"]) == expected_count
    assert batch_body["verification_summary"]["total_claims_verified"] == expected_count

    # Verify persistence via GET /api/reports and GET /api/reports/{id}
    list_resp = client.get("/api/reports")
    assert list_resp.status_code == 200
    matching = [r for r in list_resp.json() if r["report_id"] == report_id]
    assert len(matching) == 1
    assert matching[0]["is_verified"] is True
    assert matching[0]["mean_calibrated_confidence"] is not None

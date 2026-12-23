from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Body, File, HTTPException, UploadFile

from app.claims.extractor import extract_claims_for_report
from app.config import get_settings
from app.consistency.checker import analyze_report_consistency
from app.ingestion.chart_ocr import analyze_visual
from app.ingestion.pdf_parser import parse_pdf
from app.models.schemas import IngestedReport, ReportSummaryItem, VerifyReportRequest
from app.storage.repository import ReportRepository
from app.verification.service import verify_report_claims

router = APIRouter(prefix="/reports", tags=["reports"])

SAMPLE_PDF_FILENAME = "acme_fy2025_financial_report.pdf"


def _build_summary_stats(report_claims, text_blocks, tables, visuals) -> dict:
    modality_counts = {"text": 0, "table": 0, "chart": 0}
    for claim in report_claims:
        modality_counts[claim.modality] = modality_counts.get(claim.modality, 0) + 1

    mean_conf = (
        round(sum(c.extraction_confidence for c in report_claims) / len(report_claims), 3)
        if report_claims
        else 0.0
    )

    extraction_methods = sorted({c.extraction_method for c in report_claims})
    visual_methods = sorted({v.extraction_method for v in visuals})

    return {
        "total_text_blocks": len(text_blocks),
        "total_tables": len(tables),
        "total_visuals": len(visuals),
        "total_claims": len(report_claims),
        "modality_counts": modality_counts,
        "mean_extraction_confidence": mean_conf,
        "claim_extraction_methods": extraction_methods,
        "visual_extraction_methods": visual_methods,
    }


def _ingest_pdf_file(pdf_path: Path, display_filename: str) -> IngestedReport:
    settings = get_settings()
    settings.ensure_directories()
    repo = ReportRepository(settings.reports_dir)

    report_id = f"rpt_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"
    parsed = parse_pdf(pdf_path=pdf_path, report_id=report_id, extracted_dir=settings.extracted_dir)
    visuals = [analyze_visual(asset) for asset in parsed.image_assets]
    claims = extract_claims_for_report(
        report_id=report_id,
        text_blocks=parsed.text_blocks,
        tables=parsed.tables,
        visuals=visuals,
    )

    summary_stats = _build_summary_stats(claims, parsed.text_blocks, parsed.tables, visuals)
    report = IngestedReport(
        report_id=report_id,
        filename=display_filename,
        created_at=datetime.now(timezone.utc).isoformat(),
        page_count=parsed.page_count,
        text_blocks=parsed.text_blocks,
        tables=parsed.tables,
        visuals=visuals,
        claims=claims,
        summary_stats=summary_stats,
        warnings=parsed.warnings,
    )
    # Run Phase 3 internal cross-modal consistency automatically on ingestion
    analyze_report_consistency(report)
    repo.save(report)
    return report


@router.post("/ingest", response_model=IngestedReport)
async def ingest_report(file: UploadFile = File(...)) -> IngestedReport:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files (.pdf) are supported.")

    settings = get_settings()
    settings.ensure_directories()

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Uploaded file does not appear to be a valid PDF.")

    upload_path = settings.uploads_dir / f"{uuid4().hex}_{Path(file.filename).name}"
    upload_path.write_bytes(content)

    try:
        return _ingest_pdf_file(pdf_path=upload_path, display_filename=Path(file.filename).name)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to ingest PDF: {exc}") from exc


@router.post("/ingest-sample", response_model=IngestedReport)
def ingest_sample_report() -> IngestedReport:
    settings = get_settings()
    settings.ensure_directories()
    sample_path = settings.sample_data_dir / SAMPLE_PDF_FILENAME

    if not sample_path.exists():
        from tests.generate_sample_pdf import build_sample_finance_pdf

        build_sample_finance_pdf(sample_path)

    return _ingest_pdf_file(pdf_path=sample_path, display_filename=SAMPLE_PDF_FILENAME)


@router.get("", response_model=list[ReportSummaryItem])
def list_reports() -> list[ReportSummaryItem]:
    settings = get_settings()
    repo = ReportRepository(settings.reports_dir)
    return repo.list_summaries()


@router.get("/{report_id}", response_model=IngestedReport)
def get_report(report_id: str) -> IngestedReport:
    settings = get_settings()
    repo = ReportRepository(settings.reports_dir)
    report = repo.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
    return report


@router.post("/{report_id}/verify", response_model=IngestedReport)
async def verify_report(
    report_id: str,
    payload: VerifyReportRequest | None = Body(default=None),
) -> IngestedReport:
    settings = get_settings()
    repo = ReportRepository(settings.reports_dir)
    report = repo.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    opts = payload or VerifyReportRequest()
    if opts.claim_ids is not None:
        known_ids = {c.claim_id for c in report.claims}
        missing = [cid for cid in opts.claim_ids if cid not in known_ids]
        if missing:
            raise HTTPException(
                status_code=404,
                detail=f"Unknown claim_id(s) for report '{report_id}': {', '.join(missing)}",
            )

    updated = await verify_report_claims(
        report=report,
        claim_ids=opts.claim_ids,
        max_claims=opts.max_claims,
        enable_external_retrieval=opts.enable_external_retrieval,
    )
    repo.save(updated)
    return updated


@router.post("/{report_id}/claims/{claim_id}/verify", response_model=IngestedReport)
async def verify_single_report_claim(
    report_id: str,
    claim_id: str,
    enable_external_retrieval: bool = True,
) -> IngestedReport:
    settings = get_settings()
    repo = ReportRepository(settings.reports_dir)
    report = repo.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    if not any(c.claim_id == claim_id for c in report.claims):
        raise HTTPException(
            status_code=404, detail=f"Claim '{claim_id}' not found in report '{report_id}'."
        )

    updated = await verify_report_claims(
        report=report,
        claim_ids=[claim_id],
        enable_external_retrieval=enable_external_retrieval,
    )
    repo.save(updated)
    return updated


@router.post("/{report_id}/consistency", response_model=IngestedReport)
def check_report_consistency(report_id: str) -> IngestedReport:
    settings = get_settings()
    repo = ReportRepository(settings.reports_dir)
    report = repo.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    analyze_report_consistency(report)
    repo.save(report)
    return report


@router.post("/{report_id}/audit", response_model=IngestedReport)
async def run_full_report_audit(
    report_id: str,
    payload: VerifyReportRequest | None = Body(default=None),
) -> IngestedReport:
    """Run both internal cross-modal consistency checks and external 3-LLM verification."""
    settings = get_settings()
    repo = ReportRepository(settings.reports_dir)
    report = repo.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    analyze_report_consistency(report)
    opts = payload or VerifyReportRequest()
    updated = await verify_report_claims(
        report=report,
        claim_ids=opts.claim_ids,
        max_claims=opts.max_claims,
        enable_external_retrieval=opts.enable_external_retrieval,
    )
    repo.save(updated)
    return updated

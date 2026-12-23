import asyncio
from datetime import datetime, timezone

from app.models.schemas import (
    AtomicClaim,
    ClaimVerification,
    IngestedReport,
    VerificationSummary,
)
from app.verification.confidence import aggregate_verification
from app.verification.panel import run_verifier_panel
from app.verification.retriever import retrieve_evidence_for_claim


async def verify_single_claim(
    claim: AtomicClaim, enable_external_retrieval: bool = True
) -> ClaimVerification:
    """Retrieve external evidence, run the 3-LLM verifier panel, and calibrate confidence."""
    query, evidence = await retrieve_evidence_for_claim(
        claim=claim, enable_external_retrieval=enable_external_retrieval
    )
    votes = await run_verifier_panel(claim=claim, evidence=evidence)
    final_verdict, mode, confidence = aggregate_verification(
        claim=claim, evidence=evidence, votes=votes
    )
    return ClaimVerification(
        claim_id=claim.claim_id,
        final_verdict=final_verdict,
        verification_mode=mode,
        retrieval_query=query,
        evidence=evidence,
        verifier_votes=votes,
        confidence=confidence,
        verified_at=datetime.now(timezone.utc).isoformat(),
    )


def build_verification_summary(
    verifications: list[ClaimVerification],
) -> VerificationSummary | None:
    if not verifications:
        return None

    verdict_counts = {"supported": 0, "contradicted": 0, "unverifiable": 0}
    active_providers: set[str] = set()
    retrieval_sources: set[str] = set()
    total_evidence = 0

    for item in verifications:
        verdict_counts[item.final_verdict] = verdict_counts.get(item.final_verdict, 0) + 1
        total_evidence += len(item.evidence)
        for ev in item.evidence:
            retrieval_sources.add(ev.source_type)
        for vote in item.verifier_votes:
            if vote.status == "completed":
                active_providers.add(vote.provider)

    n = len(verifications)
    mean_cal = round(sum(v.confidence.calibrated_confidence for v in verifications) / n, 3)
    mean_ext = round(sum(v.confidence.extraction_certainty for v in verifications) / n, 3)
    mean_agree = round(sum(v.confidence.panel_agreement for v in verifications) / n, 3)

    return VerificationSummary(
        verified_at=datetime.now(timezone.utc).isoformat(),
        total_claims_verified=n,
        verdict_counts=verdict_counts,
        mean_calibrated_confidence=mean_cal,
        mean_extraction_certainty=mean_ext,
        mean_panel_agreement=mean_agree,
        active_providers=sorted(active_providers),
        retrieval_sources_used=sorted(retrieval_sources),
        total_evidence_items=total_evidence,
    )


async def verify_report_claims(
    report: IngestedReport,
    claim_ids: list[str] | None = None,
    max_claims: int = 25,
    enable_external_retrieval: bool = True,
    max_concurrency: int = 4,
) -> IngestedReport:
    """Verify selected (or all) claims in a report and merge results back onto the report."""
    if claim_ids is not None:
        wanted = set(claim_ids)
        targets = [c for c in report.claims if c.claim_id in wanted]
    else:
        targets = report.claims[:max_claims]

    semaphore = asyncio.Semaphore(max_concurrency)

    async def _bounded_verify(claim: AtomicClaim) -> ClaimVerification:
        async with semaphore:
            return await verify_single_claim(
                claim=claim, enable_external_retrieval=enable_external_retrieval
            )

    new_results = await asyncio.gather(*(_bounded_verify(c) for c in targets))

    # Merge with existing verifications preserving claim order
    by_claim_id = {v.claim_id: v for v in report.verifications}
    for res in new_results:
        by_claim_id[res.claim_id] = res

    ordered_verifications = [
        by_claim_id[c.claim_id] for c in report.claims if c.claim_id in by_claim_id
    ]

    report.verifications = ordered_verifications
    report.verification_summary = build_verification_summary(ordered_verifications)
    return report

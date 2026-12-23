from app.models.schemas import (
    AtomicClaim,
    ConfidenceBreakdown,
    EvidenceItem,
    ReliabilityTier,
    VerificationLabel,
    VerificationMode,
    VerifierVote,
)


def _clamp(value: float, low: float = 0.05, high: float = 0.99) -> float:
    return round(max(low, min(high, value)), 3)


def _compute_evidence_quality(evidence: list[EvidenceItem]) -> float:
    if not evidence:
        return 0.0
    top = evidence[:3]
    per_item = [0.60 * ev.relevance_score + 0.40 * ev.authority_score for ev in top]
    mean_quality = sum(per_item) / len(per_item)
    coverage_factor = min(1.0, len(evidence) / 2.0)
    return round(max(0.0, min(1.0, mean_quality * (0.65 + 0.35 * coverage_factor))), 3)


def _infer_evidence_only_verdict(
    evidence: list[EvidenceItem],
) -> tuple[VerificationLabel, float]:
    """Deterministic fallback verdict when zero LLM verifier seats are configured."""
    if not evidence:
        return "unverifiable", 0.30

    exact_or_close = [
        ev
        for ev in evidence
        if ev.relevance_score >= 0.45 and ev.numeric_match in ("exact", "close")
    ]
    mismatches = [
        ev
        for ev in evidence
        if ev.relevance_score >= 0.50 and ev.numeric_match == "mismatch"
    ]

    if exact_or_close and not mismatches:
        top = exact_or_close[0]
        raw = 0.45 + 0.25 * top.relevance_score * top.authority_score
        return "supported", min(0.68, round(raw, 3))

    if mismatches and not exact_or_close:
        top = mismatches[0]
        raw = 0.42 + 0.24 * top.relevance_score * top.authority_score
        return "contradicted", min(0.65, round(raw, 3))

    return "unverifiable", 0.40


def aggregate_verification(
    claim: AtomicClaim,
    evidence: list[EvidenceItem],
    votes: list[VerifierVote],
) -> tuple[VerificationLabel, VerificationMode, ConfidenceBreakdown]:
    """
    Combine 3-LLM panel votes, external evidence quality, and upstream multimodal
    extraction certainty into a calibrated verification verdict and confidence score.
    """
    extraction_certainty = round(max(0.0, min(1.0, claim.extraction_confidence)), 3)
    evidence_quality = _compute_evidence_quality(evidence)
    completed = [v for v in votes if v.status == "completed" and v.verdict is not None]

    # Case A: No LLM verifier seats completed -> explicit evidence-only mode (confidence capped)
    if not completed:
        verdict, raw_ev_conf = _infer_evidence_only_verdict(evidence)
        ext_factor = 0.35 + 0.65 * extraction_certainty
        penalty = round(max(0.0, 0.20 + (0.12 if not evidence else 0.0)), 3)
        calibrated = _clamp(
            min(0.68 if verdict != "unverifiable" else 0.45, raw_ev_conf * ext_factor),
            low=0.05,
            high=0.68,
        )
        tier: ReliabilityTier = "medium" if calibrated >= 0.50 else "low"
        if evidence:
            explanation = (
                f"No LLM verifier keys configured — '{verdict}' inferred from {len(evidence)} external "
                f"evidence source(s) (confidence capped; extraction certainty {round(extraction_certainty * 100)}%)."
            )
        else:
            explanation = (
                "No LLM verifier keys configured and no external evidence retrieved — "
                f"marked unverifiable (extraction certainty {round(extraction_certainty * 100)}%)."
            )
        return (
            verdict,
            "evidence_only",
            ConfidenceBreakdown(
                extraction_certainty=extraction_certainty,
                evidence_quality=evidence_quality,
                panel_agreement=0.0,
                panel_confidence=0.0,
                uncertainty_penalty=penalty,
                calibrated_confidence=calibrated,
                reliability_tier=tier,
                explanation=explanation,
            ),
        )

    # Case B: 1 to 3 LLM seats completed -> confidence-weighted aggregation
    label_weights: dict[VerificationLabel, float] = {
        "supported": 0.0,
        "contradicted": 0.0,
        "unverifiable": 0.0,
    }
    label_counts: dict[VerificationLabel, int] = {
        "supported": 0,
        "contradicted": 0,
        "unverifiable": 0,
    }

    for vote in completed:
        assert vote.verdict is not None
        weight = vote.confidence if vote.confidence is not None else 0.5
        label_weights[vote.verdict] += weight
        label_counts[vote.verdict] += 1

    # Conservative tie-breaker: if supported & contradicted tie on count and weight, choose unverifiable
    sup_w = label_weights["supported"]
    con_w = label_weights["contradicted"]
    unv_w = label_weights["unverifiable"]

    if (
        label_counts["supported"] > 0
        and label_counts["supported"] == label_counts["contradicted"]
        and abs(sup_w - con_w) < 0.05
        and sup_w >= unv_w
    ):
        final_verdict: VerificationLabel = "unverifiable"
    else:
        final_verdict = max(
            ("supported", "contradicted", "unverifiable"),
            key=lambda lbl: (label_weights[lbl], label_counts[lbl], lbl == "unverifiable"),
        )

    agreeing_votes = [v for v in completed if v.verdict == final_verdict]
    raw_agreement = len(agreeing_votes) / len(completed)

    # Discount single-seat consensus so 1 LLM cannot claim full 3-LLM panel unanimity
    if len(completed) == 1:
        verification_mode: VerificationMode = "single_llm"
        panel_agreement = 0.70
    else:
        verification_mode = "multi_llm_panel"
        panel_agreement = round(raw_agreement, 3)

    if agreeing_votes:
        panel_confidence = round(
            sum(v.confidence if v.confidence is not None else 0.5 for v in agreeing_votes)
            / len(agreeing_votes),
            3,
        )
    else:
        # Happened during a supported-vs-contradicted deadlock resolved conservatively to unverifiable
        panel_confidence = round(
            sum(v.confidence if v.confidence is not None else 0.5 for v in completed)
            / len(completed)
            * 0.55,
            3,
        )

    # Combine verification signals and propagate upstream extraction uncertainty
    verification_signal = (
        0.50 * panel_confidence + 0.30 * panel_agreement + 0.20 * evidence_quality
    )
    extraction_factor = 0.35 + 0.65 * extraction_certainty

    disagreement_penalty = (
        0.15 * (1.0 - raw_agreement) if len(completed) >= 2 and raw_agreement < 1.0 else 0.0
    )
    no_evidence_penalty = 0.18 if final_verdict != "unverifiable" and not evidence else 0.0
    low_extraction_penalty = (
        0.12 * ((0.70 - extraction_certainty) / 0.70) if extraction_certainty < 0.70 else 0.0
    )
    single_seat_penalty = 0.06 if len(completed) == 1 else 0.0

    total_penalty = round(
        min(
            0.55,
            disagreement_penalty + no_evidence_penalty + low_extraction_penalty + single_seat_penalty,
        ),
        3,
    )

    calibrated_confidence = _clamp(
        verification_signal * extraction_factor - total_penalty, low=0.05, high=0.99
    )

    if calibrated_confidence >= 0.78 and panel_agreement >= 0.66:
        tier = "high"
    elif calibrated_confidence >= 0.50:
        tier = "medium"
    else:
        tier = "low"

    agree_count = len(agreeing_votes)
    seat_summary = (
        f"{agree_count}/{len(completed)} verifier(s) agreed on '{final_verdict}'"
        if agree_count > 0
        else f"Split panel ({len(completed)} verifiers) resolved conservatively to 'unverifiable'"
    )
    ev_summary = (
        f"with {len(evidence)} external source(s)"
        if evidence
        else "with no retrieved external sources (evidence penalty applied)"
    )
    explanation = (
        f"{seat_summary} {ev_summary}; upstream extraction certainty "
        f"{round(extraction_certainty * 100)}%."
    )

    return (
        final_verdict,
        verification_mode,
        ConfidenceBreakdown(
            extraction_certainty=extraction_certainty,
            evidence_quality=evidence_quality,
            panel_agreement=panel_agreement,
            panel_confidence=panel_confidence,
            uncertainty_penalty=total_penalty,
            calibrated_confidence=calibrated_confidence,
            reliability_tier=tier,
            explanation=explanation,
        ),
    )

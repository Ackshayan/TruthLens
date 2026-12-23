from dataclasses import dataclass
from datetime import datetime, timezone
import re

from app.models.schemas import (
    AtomicClaim,
    ClaimComparisonRef,
    ConsistencyFinding,
    ConsistencySeverity,
    ConsistencyStatus,
    ConsistencySummary,
    IngestedReport,
    Modality,
)

# (canonical_key, display_name, value_kind, additive_for_rollup, aliases)
_METRIC_SPECS: list[tuple[str, str, str, bool, tuple[str, ...]]] = [
    ("operating_margin", "Operating Margin", "pct", False, ("operating margin", "op margin")),
    ("gross_margin", "Gross Margin", "pct", False, ("gross margin",)),
    ("net_margin", "Net Margin", "pct", False, ("net margin", "profit margin")),
    (
        "yoy_growth",
        "YoY Growth",
        "pct",
        False,
        ("yoy growth", "year-over-year growth", "year over year growth", "annual growth"),
    ),
    ("free_cash_flow", "Free Cash Flow", "num", True, ("free cash flow", "fcf")),
    ("net_income", "Net Income", "num", True, ("net income", "net profit", "net earnings")),
    ("ebitda", "EBITDA", "num", True, ("adjusted ebitda", "ebitda")),
    ("eps", "EPS", "num", False, ("diluted eps", "earnings per share", "eps")),
    ("revenue", "Revenue", "num", True, ("total revenue", "quarterly revenue", "net revenue", "revenue", "sales")),
    ("debt", "Debt", "num", False, ("total debt", "long-term debt", "net debt", "debt")),
    ("cash", "Cash", "num", False, ("cash and equivalents", "cash balance", "cash")),
]

_ADDITIVE_METRICS = {spec[0] for spec in _METRIC_SPECS if spec[3]}
_METRIC_DISPLAY = {spec[0]: spec[1] for spec in _METRIC_SPECS}

_QUARTER_RE = re.compile(r"\b(?:Q(?P<q1>[1-4])\s*(?P<y1>20\d{2})|(?P<q2>[1-4])Q\s*(?P<y2>20\d{2}))\b", re.IGNORECASE)
_QUARTER_ONLY_RE = re.compile(r"\bQ(?P<q>[1-4])\b", re.IGNORECASE)
_FY_RE = re.compile(r"\b(?:FY\s*|full[\s-]?year\s*)(?P<y>20\d{2})\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(20\d{2})\b")

_NUM_TOKEN_RE = re.compile(
    r"(?P<sign>-?)(?P<currency>[\$€£])?\s*(?P<num>\d+(?:,\d{3})*(?:\.\d+)?)\s*"
    r"(?P<suffix>%|percent|billion|million|thousand|bn|mn|b|m|k)?\b",
    re.IGNORECASE,
)


@dataclass
class _NormalizedObservation:
    claim: AtomicClaim
    metric_key: str
    metric_label: str
    kind: str  # "num" or "pct"
    period: str  # e.g. "Q4 2025" or "FY2025"
    base_value: float
    display_value: str
    scale_unit: str  # "%", "$M", "$B", "$K", or ""


def _is_meta_footnote(claim_text: str) -> bool:
    lower = claim_text.strip().lower()
    if lower.startswith("note:") and ("mismatch" in lower or "while table" in lower):
        return True
    if "intentional mismatch" in lower:
        return True
    return False


def _scale_from_unit_hint(hint: str | None) -> tuple[float, str]:
    text = (hint or "").lower()
    if "%" in text or "percent" in text:
        return 1.0, "%"
    if any(tok in text for tok in ("billion", "$b", "usd b", "bn")) or re.search(r"\bb\b", text):
        return 1e9, "$B"
    if any(tok in text for tok in ("million", "$m", "usd m", "mn")) or re.search(r"\bm\b", text):
        return 1e6, "$M"
    if any(tok in text for tok in ("thousand", "$k")) or re.search(r"\bk\b", text):
        return 1e3, "$K"
    return 1.0, ""


def _format_scaled_value(base_value: float, kind: str, scale_unit: str) -> tuple[float, str]:
    if kind == "pct" or scale_unit == "%":
        rounded = round(base_value, 2)
        return rounded, f"{rounded:g}%"
    if scale_unit == "$B":
        scaled = round(base_value / 1e9, 3)
        return scaled, f"${scaled:g}B"
    if scale_unit == "$M":
        scaled = round(base_value / 1e6, 2)
        return scaled, f"${scaled:g}M"
    if scale_unit == "$K":
        scaled = round(base_value / 1e3, 2)
        return scaled, f"${scaled:g}K"
    if abs(base_value) >= 1e9:
        scaled = round(base_value / 1e9, 3)
        return scaled, f"${scaled:g}B"
    if abs(base_value) >= 1e6:
        scaled = round(base_value / 1e6, 2)
        return scaled, f"${scaled:g}M"
    rounded = round(base_value, 2)
    return rounded, f"{rounded:g}"


def _canonicalize_period(text: str | None, fallback_year: str | None = None) -> str | None:
    if not text:
        return None
    q_match = _QUARTER_RE.search(text)
    if q_match:
        q = q_match.group("q1") or q_match.group("q2")
        y = q_match.group("y1") or q_match.group("y2")
        return f"Q{q} {y}"

    q_only = _QUARTER_ONLY_RE.search(text)
    if q_only and fallback_year:
        return f"Q{q_only.group('q')} {fallback_year}"

    fy_match = _FY_RE.search(text)
    if fy_match:
        return f"FY{fy_match.group('y')}"

    year_match = _YEAR_RE.search(text)
    if year_match:
        return f"FY{year_match.group(1)}"

    return None


def _match_single_metric(text: str | None) -> tuple[str, str, str] | None:
    lower = (text or "").lower()
    for key, label, kind, _, aliases in _METRIC_SPECS:
        for alias in aliases:
            if re.search(rf"\b{re.escape(alias)}\b", lower):
                return key, label, kind
    return None


def _parse_numeric_tokens(text: str, unit_hint: str | None = None) -> list[tuple[int, float, str, str]]:
    """Return list of (char_pos, base_value, kind, scale_unit) from text."""
    hint_mult, hint_unit = _scale_from_unit_hint(unit_hint)
    found: list[tuple[int, float, str, str]] = []
    for m in _NUM_TOKEN_RE.finditer(text or ""):
        raw = m.group("num").replace(",", "")
        try:
            val = float(raw)
        except ValueError:
            continue
        if m.group("sign") == "-":
            val = -val

        suffix = (m.group("suffix") or "").lower()
        currency = m.group("currency") or ""

        # Skip calendar years or table/page indices unless explicitly scaled/currency
        prefix_ctx = text[max(0, m.start() - 12) : m.start()].lower()
        if not currency and not suffix:
            if 1990 <= val <= 2035 and val.is_integer():
                continue
            if re.search(r"(?:page|table|figure|q)\s*$", prefix_ctx):
                continue

        if suffix in ("%", "percent"):
            found.append((m.start(), val, "pct", "%"))
            continue

        if suffix in ("billion", "bn", "b"):
            found.append((m.start(), val * 1e9, "num", "$B"))
        elif suffix in ("million", "mn", "m"):
            found.append((m.start(), val * 1e6, "num", "$M"))
        elif suffix in ("thousand", "k"):
            found.append((m.start(), val * 1e3, "num", "$K"))
        elif hint_unit == "%":
            found.append((m.start(), val, "pct", "%"))
        elif hint_mult != 1.0:
            found.append((m.start(), val * hint_mult, "num", hint_unit))
        else:
            found.append((m.start(), val, "num", ""))
    return found


def _infer_report_year(claims: list[AtomicClaim]) -> str | None:
    counts: dict[str, int] = {}
    for c in claims:
        for yr in _YEAR_RE.findall(f"{c.period or ''} {c.claim_text}"):
            counts[yr] = counts.get(yr, 0) + 1
    if not counts:
        return None
    return max(counts, key=lambda y: counts[y])


def _extract_observations_from_claim(
    claim: AtomicClaim, report_year: str | None
) -> list[_NormalizedObservation]:
    if _is_meta_footnote(claim.claim_text):
        return []

    observations: list[_NormalizedObservation] = []

    # Structured modalities (table & chart) map cleanly to one observation per claim
    if claim.modality in ("table", "chart"):
        metric_info = _match_single_metric(claim.metric) or _match_single_metric(claim.claim_text)
        if not metric_info:
            return []
        metric_key, metric_label, kind = metric_info

        period = _canonicalize_period(claim.period, report_year) or _canonicalize_period(
            claim.claim_text, report_year
        )
        if not period:
            return []

        unit_hint = " ".join(
            part for part in (claim.unit or "", claim.metric or "", claim.claim_text) if part
        )
        val_basis = f"{claim.value or ''} {claim.unit or ''}".strip() or claim.claim_text
        tokens = _parse_numeric_tokens(val_basis, unit_hint=unit_hint)
        matching_tokens = [t for t in tokens if t[2] == kind]
        if not matching_tokens and kind == "pct" and tokens:
            # Handle table cell "24.5" under header "Operating Margin (%)"
            pos, raw_v, _, _ = tokens[0]
            matching_tokens = [(pos, raw_v, "pct", "%")]
        if not matching_tokens:
            return []

        _, base_val, _, scale_unit = matching_tokens[0]
        _, disp = _format_scaled_value(base_val, kind, scale_unit)
        observations.append(
            _NormalizedObservation(
                claim=claim,
                metric_key=metric_key,
                metric_label=metric_label,
                kind=kind,
                period=period,
                base_value=base_val,
                display_value=disp,
                scale_unit=scale_unit,
            )
        )
        return observations

    # Narrative text claims may mention multiple metrics in one sentence (e.g., revenue + YoY growth)
    text = claim.claim_text
    lower = text.lower()
    period = _canonicalize_period(text, report_year) or _canonicalize_period(
        claim.period, report_year
    )
    if not period:
        return []

    unit_hint = claim.unit or ""
    all_nums = _parse_numeric_tokens(text, unit_hint=unit_hint)
    if not all_nums:
        return []

    matched_metrics: list[tuple[int, str, str, str]] = []
    seen_keys: set[str] = set()
    for key, label, kind, _, aliases in _METRIC_SPECS:
        if key in seen_keys:
            continue
        for alias in aliases:
            m = re.search(rf"\b{re.escape(alias)}\b", lower)
            if m:
                # Avoid matching "cash" inside "free cash flow"
                if key == "cash" and "free_cash_flow" in seen_keys:
                    continue
                seen_keys.add(key)
                matched_metrics.append((m.start(), key, label, kind))
                break

    # Fallback to structured claim.metric if regex didn't catch it
    if not matched_metrics and claim.metric:
        info = _match_single_metric(claim.metric)
        if info:
            matched_metrics.append((0, info[0], info[1], info[2]))

    for m_pos, key, label, kind in matched_metrics:
        candidates = [tok for tok in all_nums if tok[2] == kind]
        if not candidates:
            continue
        # Prefer the numeric token closest to the metric mention in the sentence
        nearest = min(candidates, key=lambda tok: abs(tok[0] - m_pos))
        _, base_val, _, scale_unit = nearest
        _, disp = _format_scaled_value(base_val, kind, scale_unit)
        observations.append(
            _NormalizedObservation(
                claim=claim,
                metric_key=key,
                metric_label=label,
                kind=kind,
                period=period,
                base_value=base_val,
                display_value=disp,
                scale_unit=scale_unit,
            )
        )

    return observations


def _to_ref(obs: _NormalizedObservation, display_scale_unit: str) -> ClaimComparisonRef:
    scaled_num, disp = _format_scaled_value(obs.base_value, obs.kind, display_scale_unit)
    return ClaimComparisonRef(
        claim_id=obs.claim.claim_id,
        modality=obs.claim.modality,
        page_number=obs.claim.page_number,
        source_element_id=obs.claim.source_element_id,
        claim_text=obs.claim.claim_text,
        parsed_value=scaled_num,
        display_value=disp,
        extraction_confidence=obs.claim.extraction_confidence,
    )


def _pick_display_scale(observations: list[_NormalizedObservation]) -> str:
    for obs in observations:
        if obs.scale_unit:
            return obs.scale_unit
    return "%" if observations and observations[0].kind == "pct" else ""


def check_claims_consistency(
    claims: list[AtomicClaim],
) -> tuple[list[ConsistencyFinding], ConsistencySummary]:
    """
    Run internal cross-modal consistency checks (text vs table vs chart) and
    quarterly-to-fiscal-year roll-up arithmetic verification across extracted claims.
    """
    report_year = _infer_report_year(claims)
    all_obs: list[_NormalizedObservation] = []
    for claim in claims:
        all_obs.extend(_extract_observations_from_claim(claim, report_year))

    findings: list[ConsistencyFinding] = []
    finding_counter = 0

    def _next_id() -> str:
        nonlocal finding_counter
        finding_counter += 1
        return f"con_{finding_counter:03d}"

    # 1. Pairwise cross-modal comparison on shared (metric_key, period, kind)
    grouped: dict[tuple[str, str, str], list[_NormalizedObservation]] = {}
    for obs in all_obs:
        grouped.setdefault((obs.metric_key, obs.period, obs.kind), []).append(obs)

    cross_modal_pairs_checked = 0
    seen_pairs: set[tuple[str, str, str]] = set()

    for (metric_key, period, kind), obs_list in grouped.items():
        if len(obs_list) < 2:
            continue

        # Deduplicate by (claim_id, metric_key)
        for i in range(len(obs_list)):
            for j in range(i + 1, len(obs_list)):
                a = obs_list[i]
                b = obs_list[j]
                if a.claim.modality == b.claim.modality:
                    continue

                pair_key = (
                    min(a.claim.claim_id, b.claim.claim_id),
                    max(a.claim.claim_id, b.claim.claim_id),
                    metric_key,
                )
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                cross_modal_pairs_checked += 1

                scale_unit = _pick_display_scale([a, b])
                ref_a = _to_ref(a, scale_unit)
                ref_b = _to_ref(b, scale_unit)

                denom = max(abs(a.base_value), abs(b.base_value), 1e-9)
                rel_diff = abs(a.base_value - b.base_value) / denom
                rel_diff_pct = round(rel_diff * 100.0, 2)
                abs_diff = round(abs(ref_a.parsed_value - ref_b.parsed_value), 3)

                pair_certainty = round(
                    min(a.claim.extraction_confidence, b.claim.extraction_confidence), 3
                )
                possible_ocr = pair_certainty < 0.70

                if rel_diff <= 0.005:
                    status: ConsistencyStatus = "consistent"
                    check_type = "cross_modal_match"
                    severity: ConsistencySeverity = "none"
                    finding_conf = round(max(0.10, min(0.99, pair_certainty * 0.96)), 3)
                    explanation = (
                        f"{a.claim.modality.title()} ({ref_a.display_value}) and "
                        f"{b.claim.modality.title()} ({ref_b.display_value}) agree on "
                        f"{a.metric_label} for {period}."
                    )
                elif rel_diff <= 0.02:
                    status = "warning"
                    check_type = "cross_modal_conflict"
                    severity = "low"
                    finding_conf = round(max(0.10, min(0.99, pair_certainty * 0.88)), 3)
                    explanation = (
                        f"Minor variance ({rel_diff_pct}%) between {a.claim.modality} "
                        f"({ref_a.display_value}) and {b.claim.modality} ({ref_b.display_value}) "
                        f"for {period} {a.metric_label}."
                    )
                else:
                    status = "contradiction"
                    check_type = "cross_modal_conflict"
                    severity = "high" if (rel_diff >= 0.05 or pair_certainty >= 0.85) else "medium"
                    finding_conf = round(max(0.10, min(0.99, pair_certainty * 0.94)), 3)
                    ocr_note = (
                        " Upstream extraction certainty is low — verify whether this is an OCR artifact."
                        if possible_ocr
                        else ""
                    )
                    explanation = (
                        f"Cross-modal contradiction: {a.claim.modality} reports {ref_a.display_value} "
                        f"while {b.claim.modality} reports {ref_b.display_value} for {period} "
                        f"{a.metric_label} ({rel_diff_pct}% difference).{ocr_note}"
                    )

                modalities: list[Modality] = sorted(
                    {a.claim.modality, b.claim.modality}
                )
                findings.append(
                    ConsistencyFinding(
                        finding_id=_next_id(),
                        check_type=check_type,  # type: ignore[arg-type]
                        status=status,
                        severity=severity,
                        metric=a.metric_label,
                        period=period,
                        modalities=modalities,
                        claims=[ref_a, ref_b],
                        relative_difference_pct=rel_diff_pct,
                        absolute_difference=abs_diff,
                        expected_value=ref_b.parsed_value if status != "consistent" else None,
                        observed_value=ref_a.parsed_value if status != "consistent" else None,
                        pair_extraction_certainty=pair_certainty,
                        finding_confidence=finding_conf,
                        possible_ocr_artifact=possible_ocr,
                        explanation=explanation,
                    )
                )

    # 2. Quarterly Roll-Up Arithmetic Checks (Q1 + Q2 + Q3 + Q4 == FY total)
    quarterly_buckets: dict[tuple[str, str, str], dict[str, _NormalizedObservation]] = {}
    fy_obs_by_metric_year: dict[tuple[str, str], list[_NormalizedObservation]] = {}

    for obs in all_obs:
        if obs.metric_key not in _ADDITIVE_METRICS or obs.kind != "num":
            continue
        q_m = re.fullmatch(r"Q([1-4])\s+(20\d{2})", obs.period)
        if q_m:
            q_label, yr = f"Q{q_m.group(1)}", q_m.group(2)
            bucket = quarterly_buckets.setdefault((obs.metric_key, obs.claim.modality, yr), {})
            if q_label not in bucket:
                bucket[q_label] = obs
            continue
        fy_m = re.fullmatch(r"FY(20\d{2})", obs.period)
        if fy_m:
            yr = fy_m.group(1)
            fy_obs_by_metric_year.setdefault((obs.metric_key, yr), []).append(obs)

    rollup_checks_performed = 0
    modality_priority = {"table": 0, "chart": 1, "text": 2}
    checked_rollup_targets: set[tuple[str, str, str]] = set()

    sorted_buckets = sorted(
        quarterly_buckets.items(),
        key=lambda kv: modality_priority.get(kv[0][1], 9),
    )

    for (metric_key, src_modality, yr), q_map in sorted_buckets:
        if len(q_map) != 4:
            continue
        fy_targets = fy_obs_by_metric_year.get((metric_key, yr), [])
        if not fy_targets:
            continue

        q_ordered = [q_map["Q1"], q_map["Q2"], q_map["Q3"], q_map["Q4"]]
        q_sum_base = sum(item.base_value for item in q_ordered)

        for fy_obs in fy_targets:
            target_key = (metric_key, yr, fy_obs.claim.claim_id)
            if target_key in checked_rollup_targets:
                continue
            checked_rollup_targets.add(target_key)
            rollup_checks_performed += 1

            scale_unit = _pick_display_scale([fy_obs, *q_ordered])
            q_sum_scaled, q_sum_disp = _format_scaled_value(q_sum_base, "num", scale_unit)
            fy_ref = _to_ref(fy_obs, scale_unit)
            q_refs = [_to_ref(q, scale_unit) for q in q_ordered]

            denom = max(abs(q_sum_base), abs(fy_obs.base_value), 1e-9)
            rel_diff = abs(q_sum_base - fy_obs.base_value) / denom
            rel_diff_pct = round(rel_diff * 100.0, 2)
            abs_diff = round(abs(q_sum_scaled - fy_ref.parsed_value), 3)

            min_certainty = round(
                min([fy_obs.claim.extraction_confidence, *(q.claim.extraction_confidence for q in q_ordered)]),
                3,
            )
            possible_ocr = min_certainty < 0.70

            if rel_diff <= 0.01:
                status = "consistent"
                check_type = "quarterly_rollup_match"
                severity = "none"
                finding_conf = round(max(0.10, min(0.99, min_certainty * 0.96)), 3)
                explanation = (
                    f"Quarterly roll-up verified: {src_modality} Q1–Q4 {yr} {_METRIC_DISPLAY[metric_key]} "
                    f"sums to {q_sum_disp}, matching {fy_obs.claim.modality} FY{yr} total ({fy_ref.display_value})."
                )
            else:
                status = "contradiction"
                check_type = "quarterly_rollup_conflict"
                severity = "high" if rel_diff >= 0.03 else "medium"
                finding_conf = round(max(0.10, min(0.99, min_certainty * 0.93)), 3)
                explanation = (
                    f"Quarterly roll-up mismatch: {src_modality} Q1–Q4 {yr} {_METRIC_DISPLAY[metric_key]} "
                    f"sums to {q_sum_disp}, but {fy_obs.claim.modality} reports FY{yr} total of "
                    f"{fy_ref.display_value} ({rel_diff_pct}% variance)."
                )

            modalities = sorted({fy_obs.claim.modality, *(q.claim.modality for q in q_ordered)})
            findings.append(
                ConsistencyFinding(
                    finding_id=_next_id(),
                    check_type=check_type,  # type: ignore[arg-type]
                    status=status,
                    severity=severity,
                    metric=_METRIC_DISPLAY[metric_key],
                    period=f"FY{yr} (Q1–Q4 Roll-Up)",
                    modalities=modalities,
                    claims=[fy_ref, *q_refs],
                    relative_difference_pct=rel_diff_pct,
                    absolute_difference=abs_diff,
                    expected_value=q_sum_scaled,
                    observed_value=fy_ref.parsed_value,
                    pair_extraction_certainty=min_certainty,
                    finding_confidence=finding_conf,
                    possible_ocr_artifact=possible_ocr,
                    explanation=explanation,
                )
            )

    # Sort contradictions first, then warnings, then matches
    status_order = {"contradiction": 0, "warning": 1, "consistent": 2}
    severity_order = {"high": 0, "medium": 1, "low": 2, "none": 3}
    findings.sort(
        key=lambda f: (
            status_order[f.status],
            severity_order[f.severity],
            -f.relative_difference_pct,
        )
    )

    consistent_count = sum(1 for f in findings if f.status == "consistent")
    contradiction_count = sum(1 for f in findings if f.status == "contradiction")
    warning_count = sum(1 for f in findings if f.status == "warning")

    flagged_ids: list[str] = []
    seen_flagged: set[str] = set()
    for f in findings:
        if f.status in ("contradiction", "warning"):
            for ref in f.claims:
                if ref.claim_id not in seen_flagged:
                    seen_flagged.add(ref.claim_id)
                    flagged_ids.append(ref.claim_id)

    if findings:
        weighted_score = (consistent_count + 0.5 * warning_count) / len(findings)
        consistency_score = round(max(0.0, min(1.0, weighted_score)), 3)
    else:
        consistency_score = 1.0

    summary = ConsistencySummary(
        checked_at=datetime.now(timezone.utc).isoformat(),
        total_findings=len(findings),
        consistent_count=consistent_count,
        contradiction_count=contradiction_count,
        warning_count=warning_count,
        cross_modal_pairs_checked=cross_modal_pairs_checked,
        rollup_checks_performed=rollup_checks_performed,
        consistency_score=consistency_score,
        flagged_claim_ids=flagged_ids,
    )

    return findings, summary


def analyze_report_consistency(report: IngestedReport) -> IngestedReport:
    """Compute and attach Phase 3 internal cross-modal consistency results to a report."""
    findings, summary = check_claims_consistency(report.claims)
    report.consistency_findings = findings
    report.consistency_summary = summary
    return report

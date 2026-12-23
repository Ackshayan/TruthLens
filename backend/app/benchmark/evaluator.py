from datetime import datetime, timezone
import json
from pathlib import Path
import time

from app.consistency.checker import check_claims_consistency
from app.models.schemas import (
    AtomicClaim,
    BenchmarkCaseResult,
    BenchmarkMetrics,
    BenchmarkRunResult,
    CalibrationScenarioResult,
    EvidenceItem,
    VerifierVote,
)
from app.verification.confidence import aggregate_verification

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DATASET_PATH = PROJECT_ROOT / "benchmark" / "dataset.json"


def load_benchmark_dataset(dataset_path: Path | None = None) -> dict:
    path = (dataset_path or DEFAULT_DATASET_PATH).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Benchmark dataset not found at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _compute_ece(pairs: list[tuple[float, float]], num_bins: int = 5) -> float:
    """Compute Expected Calibration Error across equal-width confidence bins."""
    if not pairs:
        return 0.0
    total = len(pairs)
    ece = 0.0
    for bin_idx in range(num_bins):
        low = bin_idx / num_bins
        high = (bin_idx + 1) / num_bins
        in_bin = [
            (conf, acc)
            for conf, acc in pairs
            if (low <= conf < high) or (bin_idx == num_bins - 1 and conf == 1.0)
        ]
        if not in_bin:
            continue
        avg_conf = sum(c for c, _ in in_bin) / len(in_bin)
        avg_acc = sum(a for _, a in in_bin) / len(in_bin)
        ece += (len(in_bin) / total) * abs(avg_conf - avg_acc)
    return round(min(1.0, max(0.0, ece)), 4)


def run_finance_benchmark(dataset_path: Path | None = None) -> BenchmarkRunResult:
    """Execute the full TruthLens Finance Evaluation Benchmark suite."""
    dataset = load_benchmark_dataset(dataset_path)

    # 1. Cross-modal & roll-up consistency cases
    cross_modal_results: list[BenchmarkCaseResult] = []
    tp = fp = tn = fn = 0
    rollup_correct = 0
    ocr_expected_total = 0
    ocr_detected_hits = 0

    for case in dataset.get("cross_modal_cases", []):
        case_id = str(case["case_id"])
        claims: list[AtomicClaim] = []
        for idx, raw_claim in enumerate(case.get("claims", []), start=1):
            modality = raw_claim["modality"]
            claims.append(
                AtomicClaim(
                    claim_id=str(raw_claim["claim_id"]),
                    report_id=f"bench_{case_id}",
                    claim_text=str(raw_claim["claim_text"]),
                    modality=modality,
                    source_element_id=f"{modality[:3]}_p1_{idx}",
                    page_number=int(raw_claim.get("page_number", 1)),
                    entity=raw_claim.get("entity"),
                    metric=raw_claim.get("metric"),
                    value=raw_claim.get("value"),
                    unit=raw_claim.get("unit"),
                    period=raw_claim.get("period"),
                    extraction_confidence=float(raw_claim.get("extraction_confidence", 0.95)),
                    extraction_method="benchmark_ground_truth",
                )
            )

        started = time.perf_counter()
        findings, summary = check_claims_consistency(claims)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

        expected_conflicts = int(case.get("expected_contradictions", 0))
        detected_conflicts = summary.contradiction_count

        expected_rollup = bool(case.get("expected_rollup_conflict", False))
        detected_rollup = any(
            f.check_type == "quarterly_rollup_conflict" for f in findings
        )

        expected_ocr = bool(case.get("expected_ocr_artifact", False))
        detected_ocr = any(f.possible_ocr_artifact for f in findings)

        # Case-level confusion matrix for conflict detection
        expected_has_conflict = expected_conflicts > 0
        detected_has_conflict = detected_conflicts > 0
        if expected_has_conflict and detected_has_conflict:
            tp += 1
        elif not expected_has_conflict and detected_has_conflict:
            fp += 1
        elif not expected_has_conflict and not detected_has_conflict:
            tn += 1
        else:
            fn += 1

        if expected_rollup == detected_rollup:
            rollup_correct += 1
        if expected_ocr:
            ocr_expected_total += 1
            if detected_ocr:
                ocr_detected_hits += 1

        passed = (
            detected_conflicts == expected_conflicts
            and detected_rollup == expected_rollup
            and detected_ocr == expected_ocr
        )

        cross_modal_results.append(
            BenchmarkCaseResult(
                case_id=case_id,
                title=str(case["title"]),
                category=str(case.get("category", "general")),
                description=str(case.get("description", "")),
                claim_count=len(claims),
                expected_contradictions=expected_conflicts,
                detected_contradictions=detected_conflicts,
                expected_rollup_conflict=expected_rollup,
                detected_rollup_conflict=detected_rollup,
                expected_ocr_artifact=expected_ocr,
                detected_ocr_artifact=detected_ocr,
                consistency_score=summary.consistency_score,
                passed=passed,
                latency_ms=elapsed_ms,
            )
        )

    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if (precision + recall) > 0
        else 0.0
    )
    fpr = round(fp / (fp + tn), 4) if (fp + tn) > 0 else 0.0
    rollup_acc = (
        round(rollup_correct / len(cross_modal_results), 4)
        if cross_modal_results
        else 1.0
    )
    ocr_recall = (
        round(ocr_detected_hits / ocr_expected_total, 4)
        if ocr_expected_total > 0
        else 1.0
    )

    # 2. Confidence calibration & uncertainty propagation scenarios
    calibration_results: list[CalibrationScenarioResult] = []
    ece_pairs: list[tuple[float, float]] = []
    high_ocr_conf: float | None = None
    low_ocr_conf: float | None = None

    for scenario in dataset.get("calibration_scenarios", []):
        scen_id = str(scenario["scenario_id"])
        ext_conf = float(scenario["extraction_confidence"])
        claim = AtomicClaim(
            claim_id=f"cal_{scen_id}",
            report_id="bench_calibration",
            claim_text=str(scenario["title"]),
            modality="chart" if ext_conf < 0.70 else "text",
            source_element_id="bench_el_1",
            page_number=1,
            extraction_confidence=ext_conf,
            extraction_method="benchmark_ground_truth",
        )
        evidence = [EvidenceItem.model_validate(ev) for ev in scenario.get("evidence", [])]
        votes = [VerifierVote.model_validate(v) for v in scenario.get("votes", [])]

        pred_verdict, _, breakdown = aggregate_verification(claim, evidence, votes)
        expected_verdict = scenario["expected_verdict"]
        expected_tier = scenario["expected_tier"]

        verdict_ok = pred_verdict == expected_verdict
        tier_ok = breakdown.reliability_tier == expected_tier

        # Target probability for Brier / ECE:
        # 1.0 when verdict is decisive & correct, 0.5 for conservative unverifiable, 0.0 if wrong
        if not verdict_ok:
            outcome = 0.0
        elif pred_verdict == "unverifiable":
            outcome = 0.35
        else:
            outcome = 1.0

        brier = round((breakdown.calibrated_confidence - outcome) ** 2, 4)
        ece_pairs.append((breakdown.calibrated_confidence, 1.0 if verdict_ok else 0.0))

        if scen_id == "cal_unanimous_high_ocr":
            high_ocr_conf = breakdown.calibrated_confidence
        elif scenario.get("is_low_ocr_pair"):
            low_ocr_conf = breakdown.calibrated_confidence

        calibration_results.append(
            CalibrationScenarioResult(
                scenario_id=scen_id,
                title=str(scenario["title"]),
                extraction_confidence=ext_conf,
                expected_verdict=expected_verdict,
                predicted_verdict=pred_verdict,
                expected_tier=expected_tier,
                predicted_tier=breakdown.reliability_tier,
                calibrated_confidence=breakdown.calibrated_confidence,
                panel_agreement=breakdown.panel_agreement,
                brier_error=brier,
                verdict_correct=verdict_ok,
                tier_correct=tier_ok,
                passed=verdict_ok and tier_ok,
            )
        )

    total_cal = len(calibration_results)
    cal_verdict_acc = (
        round(sum(1 for r in calibration_results if r.verdict_correct) / total_cal, 4)
        if total_cal
        else 1.0
    )
    brier_score = (
        round(sum(r.brier_error for r in calibration_results) / total_cal, 4)
        if total_cal
        else 0.0
    )
    ece = _compute_ece(ece_pairs)
    ocr_dampening = (
        round(high_ocr_conf - low_ocr_conf, 3)
        if (high_ocr_conf is not None and low_ocr_conf is not None)
        else 0.0
    )

    total_cases = len(cross_modal_results) + total_cal
    cases_passed = sum(1 for c in cross_modal_results if c.passed) + sum(
        1 for c in calibration_results if c.passed
    )
    pass_rate = round(cases_passed / total_cases, 4) if total_cases else 1.0

    metrics = BenchmarkMetrics(
        total_cases=total_cases,
        cases_passed=cases_passed,
        case_pass_rate=pass_rate,
        conflict_precision=precision,
        conflict_recall=recall,
        conflict_f1=f1,
        false_positive_rate=fpr,
        rollup_accuracy=rollup_acc,
        ocr_artifact_recall=ocr_recall,
        calibration_scenarios_total=total_cal,
        calibration_verdict_accuracy=cal_verdict_acc,
        calibration_brier_score=brier_score,
        calibration_ece=ece,
        ocr_confidence_dampening=ocr_dampening,
    )

    return BenchmarkRunResult(
        benchmark_version=str(dataset.get("benchmark_version", "1.0.0")),
        name=str(dataset.get("name", "TruthLens Finance Benchmark")),
        description=str(dataset.get("description", "")),
        executed_at=datetime.now(timezone.utc).isoformat(),
        metrics=metrics,
        cross_modal_results=cross_modal_results,
        calibration_results=calibration_results,
    )

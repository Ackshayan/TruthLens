"""Standalone CLI runner for the TruthLens Finance Multimodal Evaluation Benchmark."""

import argparse
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.benchmark.evaluator import run_finance_benchmark  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the TruthLens Finance Evaluation Benchmark suite."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT_DIR / "benchmark" / "dataset.json",
        help="Path to benchmark dataset JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT_DIR / "benchmark" / "latest_results.json",
        help="Path to write JSON evaluation output.",
    )
    args = parser.parse_args()

    result = run_finance_benchmark(args.dataset)
    m = result.metrics

    print("=" * 72)
    print(f" {result.name} (v{result.benchmark_version})")
    print("=" * 72)
    print(f" Overall Pass Rate        : {m.cases_passed}/{m.total_cases} ({m.case_pass_rate * 100:.1f}%)")
    print(f" Conflict Precision / Rec : {m.conflict_precision * 100:.1f}% / {m.conflict_recall * 100:.1f}% (F1 = {m.conflict_f1 * 100:.1f}%)")
    print(f" False Positive Rate      : {m.false_positive_rate * 100:.1f}%")
    print(f" Roll-Up Check Accuracy   : {m.rollup_accuracy * 100:.1f}%")
    print(f" OCR Artifact Recall      : {m.ocr_artifact_recall * 100:.1f}%")
    print(f" Verdict Accuracy (Calib) : {m.calibration_verdict_accuracy * 100:.1f}%")
    print(f" Brier Score / ECE        : {m.calibration_brier_score:.4f} / {m.calibration_ece:.4f}")
    print(f" Low-OCR Conf Dampening   : -{m.ocr_confidence_dampening * 100:.1f} pts")
    print("-" * 72)

    for case in result.cross_modal_results:
        status = "PASS" if case.passed else "FAIL"
        print(
            f" [{status}] {case.case_id:<28} conflicts={case.detected_contradictions}/{case.expected_contradictions} "
            f"rollup={case.detected_rollup_conflict} ocr_flag={case.detected_ocr_artifact} ({case.latency_ms:.2f}ms)"
        )

    print("-" * 72)
    for cal in result.calibration_results:
        status = "PASS" if cal.passed else "FAIL"
        print(
            f" [{status}] {cal.scenario_id:<28} verdict={cal.predicted_verdict:<12} "
            f"conf={cal.calibrated_confidence * 100:5.1f}% tier={cal.predicted_tier:<6} brier={cal.brier_error:.4f}"
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    print("=" * 72)
    print(f" Results saved to: {args.output}")

    return 0 if m.cases_passed == m.total_cases else 1


if __name__ == "__main__":
    raise SystemExit(main())

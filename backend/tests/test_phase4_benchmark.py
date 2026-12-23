from fastapi.testclient import TestClient

from app.benchmark.evaluator import run_finance_benchmark
from app.main import app

client = TestClient(app)


def test_health_reports_phase4_benchmark():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["phase"] == 4
    assert body["capabilities"]["benchmark_suite"] is True


def test_finance_benchmark_passes_all_cases():
    result = run_finance_benchmark()
    m = result.metrics

    assert m.total_cases == 12
    assert m.cases_passed == m.total_cases, (
        "Failed cases: "
        + ", ".join(c.case_id for c in result.cross_modal_results if not c.passed)
        + " | "
        + ", ".join(s.scenario_id for s in result.calibration_results if not s.passed)
    )
    assert m.conflict_f1 == 1.0
    assert m.false_positive_rate == 0.0
    assert m.rollup_accuracy == 1.0
    assert m.ocr_artifact_recall == 1.0
    assert m.calibration_verdict_accuracy == 1.0
    assert m.ocr_confidence_dampening >= 0.25


def test_benchmark_api_endpoints():
    cases_resp = client.get("/api/benchmark/cases")
    assert cases_resp.status_code == 200
    cases_body = cases_resp.json()
    assert cases_body["cross_modal_case_count"] == 6
    assert cases_body["calibration_scenario_count"] == 6

    run_resp = client.post("/api/benchmark/run")
    assert run_resp.status_code == 200, run_resp.text
    run_body = run_resp.json()
    assert run_body["metrics"]["case_pass_rate"] == 1.0
    assert len(run_body["cross_modal_results"]) == 6
    assert len(run_body["calibration_results"]) == 6

    latest_resp = client.get("/api/benchmark/latest")
    assert latest_resp.status_code == 200
    assert latest_resp.json()["executed_at"] == run_body["executed_at"]

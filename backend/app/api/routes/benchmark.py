import json

from fastapi import APIRouter, HTTPException

from app.benchmark.evaluator import load_benchmark_dataset, run_finance_benchmark
from app.config import get_settings
from app.models.schemas import BenchmarkRunResult

router = APIRouter(prefix="/benchmark", tags=["benchmark"])


@router.get("/cases")
def list_benchmark_cases() -> dict:
    try:
        dataset = load_benchmark_dataset()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {
        "benchmark_version": dataset.get("benchmark_version", "1.0.0"),
        "name": dataset.get("name", "TruthLens Finance Benchmark"),
        "description": dataset.get("description", ""),
        "cross_modal_case_count": len(dataset.get("cross_modal_cases", [])),
        "calibration_scenario_count": len(dataset.get("calibration_scenarios", [])),
        "cross_modal_cases": [
            {
                "case_id": c["case_id"],
                "title": c["title"],
                "category": c.get("category", "general"),
                "description": c.get("description", ""),
                "claim_count": len(c.get("claims", [])),
            }
            for c in dataset.get("cross_modal_cases", [])
        ],
    }


@router.post("/run", response_model=BenchmarkRunResult)
def execute_benchmark() -> BenchmarkRunResult:
    settings = get_settings()
    settings.ensure_directories()
    try:
        result = run_finance_benchmark()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    cache_path = settings.data_dir / "benchmark_latest.json"
    cache_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return result


@router.get("/latest", response_model=BenchmarkRunResult)
def get_latest_benchmark() -> BenchmarkRunResult:
    settings = get_settings()
    settings.ensure_directories()
    cache_path = settings.data_dir / "benchmark_latest.json"
    if cache_path.exists():
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            return BenchmarkRunResult.model_validate(payload)
        except Exception:
            pass
    return execute_benchmark()

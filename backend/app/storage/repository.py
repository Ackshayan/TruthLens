import json
from pathlib import Path

from app.models.schemas import IngestedReport, ReportSummaryItem


class ReportRepository:
    def __init__(self, reports_dir: Path) -> None:
        self.reports_dir = reports_dir
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, report_id: str) -> Path:
        safe_id = "".join(c for c in report_id if c.isalnum() or c in ("-", "_"))
        if not safe_id:
            raise ValueError("Invalid report_id.")
        base = self.reports_dir.resolve()
        candidate = (base / f"{safe_id}.json").resolve()
        if candidate.parent != base:
            raise ValueError("Invalid report_id path.")
        return candidate

    def save(self, report: IngestedReport) -> Path:
        path = self._path_for(report.report_id)
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return path

    def get(self, report_id: str) -> IngestedReport | None:
        try:
            path = self._path_for(report_id)
        except ValueError:
            return None
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return IngestedReport.model_validate(data)

    def list_summaries(self) -> list[ReportSummaryItem]:
        summaries: list[ReportSummaryItem] = []
        for file_path in self.reports_dir.glob("*.json"):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                report = IngestedReport.model_validate(data)
                stats = report.summary_stats or {}
                v_summary = report.verification_summary
                c_summary = report.consistency_summary
                summaries.append(
                    ReportSummaryItem(
                        report_id=report.report_id,
                        filename=report.filename,
                        created_at=report.created_at,
                        page_count=report.page_count,
                        total_claims=int(stats.get("total_claims", len(report.claims))),
                        modality_counts=stats.get("modality_counts", {}),
                        mean_extraction_confidence=float(
                            stats.get("mean_extraction_confidence", 0.0)
                        ),
                        is_verified=v_summary is not None and v_summary.total_claims_verified > 0,
                        verdict_counts=v_summary.verdict_counts if v_summary else {},
                        mean_calibrated_confidence=(
                            v_summary.mean_calibrated_confidence if v_summary else None
                        ),
                        consistency_score=(
                            c_summary.consistency_score if c_summary else None
                        ),
                        contradiction_count=(
                            c_summary.contradiction_count if c_summary else 0
                        ),
                    )
                )
            except Exception:
                continue

        summaries.sort(key=lambda item: item.created_at, reverse=True)
        return summaries

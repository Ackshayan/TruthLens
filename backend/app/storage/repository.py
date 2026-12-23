import json
from pathlib import Path

from app.models.schemas import IngestedReport, ReportSummaryItem


class ReportRepository:
    def __init__(self, reports_dir: Path) -> None:
        self.reports_dir = reports_dir
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, report_id: str) -> Path:
        safe_id = "".join(c for c in report_id if c.isalnum() or c in ("-", "_"))
        return self.reports_dir / f"{safe_id}.json"

    def save(self, report: IngestedReport) -> Path:
        path = self._path_for(report.report_id)
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return path

    def get(self, report_id: str) -> IngestedReport | None:
        path = self._path_for(report_id)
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
                    )
                )
            except Exception:
                continue

        summaries.sort(key=lambda item: item.created_at, reverse=True)
        return summaries

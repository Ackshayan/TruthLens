from typing import Any, Literal
from pydantic import BaseModel, Field


Modality = Literal["text", "table", "chart"]


class BoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float


class ExtractedTextBlock(BaseModel):
    element_id: str
    page_number: int
    text: str
    bbox: BoundingBox | None = None
    is_scanned_page: bool = False
    extraction_confidence: float = Field(ge=0.0, le=1.0)


class ExtractedTable(BaseModel):
    element_id: str
    page_number: int
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    markdown: str = ""
    bbox: BoundingBox | None = None
    extraction_confidence: float = Field(ge=0.0, le=1.0)


class ChartDataPoint(BaseModel):
    label: str
    series: str | None = None
    value: float | str
    unit: str | None = None


class ExtractedVisual(BaseModel):
    element_id: str
    page_number: int
    image_path: str
    image_url: str
    width: int
    height: int
    bbox: BoundingBox | None = None
    visual_type: str = "unknown"
    ocr_text: str = ""
    ocr_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    chart_title: str | None = None
    data_points: list[ChartDataPoint] = Field(default_factory=list)
    summary: str | None = None
    extraction_confidence: float = Field(ge=0.0, le=1.0)
    extraction_method: str = "rapidocr_fallback"


class AtomicClaim(BaseModel):
    claim_id: str
    report_id: str
    claim_text: str
    modality: Modality
    source_element_id: str
    page_number: int
    bbox: BoundingBox | None = None
    entity: str | None = None
    metric: str | None = None
    value: str | None = None
    unit: str | None = None
    period: str | None = None
    extraction_confidence: float = Field(ge=0.0, le=1.0)
    extraction_method: str = "deterministic_fallback"


class IngestedReport(BaseModel):
    report_id: str
    filename: str
    created_at: str
    page_count: int
    text_blocks: list[ExtractedTextBlock] = Field(default_factory=list)
    tables: list[ExtractedTable] = Field(default_factory=list)
    visuals: list[ExtractedVisual] = Field(default_factory=list)
    claims: list[AtomicClaim] = Field(default_factory=list)
    summary_stats: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class ReportSummaryItem(BaseModel):
    report_id: str
    filename: str
    created_at: str
    page_count: int
    total_claims: int
    modality_counts: dict[str, int] = Field(default_factory=dict)
    mean_extraction_confidence: float = Field(ge=0.0, le=1.0)

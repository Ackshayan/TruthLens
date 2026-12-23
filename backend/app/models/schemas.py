from typing import Any, Literal
from pydantic import BaseModel, Field


Modality = Literal["text", "table", "chart"]
VerificationLabel = Literal["supported", "contradicted", "unverifiable"]
VerifierProvider = Literal["gemini", "openai", "deepseek"]
VerifierSeatStatus = Literal["completed", "unconfigured", "error"]
EvidenceSourceType = Literal["tavily", "sec_edgar", "wikipedia", "duckduckgo"]
NumericMatchStatus = Literal["exact", "close", "mismatch", "none"]
VerificationMode = Literal["multi_llm_panel", "single_llm", "evidence_only"]
ReliabilityTier = Literal["high", "medium", "low"]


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


class EvidenceItem(BaseModel):
    evidence_id: str
    source_type: EvidenceSourceType
    title: str
    url: str
    domain: str
    snippet: str
    published_date: str | None = None
    authority_score: float = Field(ge=0.0, le=1.0)
    relevance_score: float = Field(ge=0.0, le=1.0)
    numeric_match: NumericMatchStatus = "none"


class VerifierVote(BaseModel):
    provider: VerifierProvider
    model: str
    status: VerifierSeatStatus
    verdict: VerificationLabel | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    rationale: str = ""
    cited_evidence_ids: list[str] = Field(default_factory=list)
    latency_ms: int | None = None
    error_message: str | None = None


class ConfidenceBreakdown(BaseModel):
    extraction_certainty: float = Field(ge=0.0, le=1.0)
    evidence_quality: float = Field(ge=0.0, le=1.0)
    panel_agreement: float = Field(ge=0.0, le=1.0)
    panel_confidence: float = Field(ge=0.0, le=1.0)
    uncertainty_penalty: float = Field(ge=0.0, le=1.0)
    calibrated_confidence: float = Field(ge=0.0, le=1.0)
    reliability_tier: ReliabilityTier
    explanation: str


class ClaimVerification(BaseModel):
    claim_id: str
    final_verdict: VerificationLabel
    verification_mode: VerificationMode
    retrieval_query: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    verifier_votes: list[VerifierVote] = Field(default_factory=list)
    confidence: ConfidenceBreakdown
    verified_at: str


class VerificationSummary(BaseModel):
    verified_at: str
    total_claims_verified: int
    verdict_counts: dict[str, int] = Field(default_factory=dict)
    mean_calibrated_confidence: float = Field(ge=0.0, le=1.0)
    mean_extraction_certainty: float = Field(ge=0.0, le=1.0)
    mean_panel_agreement: float = Field(ge=0.0, le=1.0)
    active_providers: list[str] = Field(default_factory=list)
    retrieval_sources_used: list[str] = Field(default_factory=list)
    total_evidence_items: int = 0


class VerifyReportRequest(BaseModel):
    claim_ids: list[str] | None = None
    max_claims: int = Field(default=25, ge=1, le=100)
    enable_external_retrieval: bool = True


class IngestedReport(BaseModel):
    report_id: str
    filename: str
    created_at: str
    page_count: int
    text_blocks: list[ExtractedTextBlock] = Field(default_factory=list)
    tables: list[ExtractedTable] = Field(default_factory=list)
    visuals: list[ExtractedVisual] = Field(default_factory=list)
    claims: list[AtomicClaim] = Field(default_factory=list)
    verifications: list[ClaimVerification] = Field(default_factory=list)
    verification_summary: VerificationSummary | None = None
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
    is_verified: bool = False
    verdict_counts: dict[str, int] = Field(default_factory=dict)
    mean_calibrated_confidence: float | None = Field(default=None, ge=0.0, le=1.0)

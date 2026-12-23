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
ConsistencyStatus = Literal["consistent", "contradiction", "warning"]
ConsistencyCheckType = Literal[
    "cross_modal_match",
    "cross_modal_conflict",
    "quarterly_rollup_match",
    "quarterly_rollup_conflict",
]
ConsistencySeverity = Literal["none", "low", "medium", "high"]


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


class ClaimComparisonRef(BaseModel):
    claim_id: str
    modality: Modality
    page_number: int
    source_element_id: str
    claim_text: str
    parsed_value: float
    display_value: str
    extraction_confidence: float = Field(ge=0.0, le=1.0)


class ConsistencyFinding(BaseModel):
    finding_id: str
    check_type: ConsistencyCheckType
    status: ConsistencyStatus
    severity: ConsistencySeverity
    metric: str
    period: str
    modalities: list[Modality] = Field(default_factory=list)
    claims: list[ClaimComparisonRef] = Field(default_factory=list)
    relative_difference_pct: float = Field(ge=0.0)
    absolute_difference: float = Field(ge=0.0)
    expected_value: float | None = None
    observed_value: float | None = None
    pair_extraction_certainty: float = Field(ge=0.0, le=1.0)
    finding_confidence: float = Field(ge=0.0, le=1.0)
    possible_ocr_artifact: bool = False
    explanation: str


class ConsistencySummary(BaseModel):
    checked_at: str
    total_findings: int
    consistent_count: int
    contradiction_count: int
    warning_count: int
    cross_modal_pairs_checked: int
    rollup_checks_performed: int
    consistency_score: float = Field(ge=0.0, le=1.0)
    flagged_claim_ids: list[str] = Field(default_factory=list)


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
    consistency_findings: list[ConsistencyFinding] = Field(default_factory=list)
    consistency_summary: ConsistencySummary | None = None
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
    consistency_score: float | None = Field(default=None, ge=0.0, le=1.0)
    contradiction_count: int = 0


class BenchmarkCaseResult(BaseModel):
    case_id: str
    title: str
    category: str
    description: str
    claim_count: int
    expected_contradictions: int
    detected_contradictions: int
    expected_rollup_conflict: bool
    detected_rollup_conflict: bool
    expected_ocr_artifact: bool
    detected_ocr_artifact: bool
    consistency_score: float = Field(ge=0.0, le=1.0)
    passed: bool
    latency_ms: float = Field(ge=0.0)


class CalibrationScenarioResult(BaseModel):
    scenario_id: str
    title: str
    extraction_confidence: float = Field(ge=0.0, le=1.0)
    expected_verdict: VerificationLabel
    predicted_verdict: VerificationLabel
    expected_tier: ReliabilityTier
    predicted_tier: ReliabilityTier
    calibrated_confidence: float = Field(ge=0.0, le=1.0)
    panel_agreement: float = Field(ge=0.0, le=1.0)
    brier_error: float = Field(ge=0.0, le=1.0)
    verdict_correct: bool
    tier_correct: bool
    passed: bool


class BenchmarkMetrics(BaseModel):
    total_cases: int
    cases_passed: int
    case_pass_rate: float = Field(ge=0.0, le=1.0)
    conflict_precision: float = Field(ge=0.0, le=1.0)
    conflict_recall: float = Field(ge=0.0, le=1.0)
    conflict_f1: float = Field(ge=0.0, le=1.0)
    false_positive_rate: float = Field(ge=0.0, le=1.0)
    rollup_accuracy: float = Field(ge=0.0, le=1.0)
    ocr_artifact_recall: float = Field(ge=0.0, le=1.0)
    calibration_scenarios_total: int
    calibration_verdict_accuracy: float = Field(ge=0.0, le=1.0)
    calibration_brier_score: float = Field(ge=0.0, le=1.0)
    calibration_ece: float = Field(ge=0.0, le=1.0)
    ocr_confidence_dampening: float


class BenchmarkRunResult(BaseModel):
    benchmark_version: str
    name: str
    description: str
    executed_at: str
    metrics: BenchmarkMetrics
    cross_modal_results: list[BenchmarkCaseResult] = Field(default_factory=list)
    calibration_results: list[CalibrationScenarioResult] = Field(default_factory=list)

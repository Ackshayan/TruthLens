export type Modality = "text" | "table" | "chart";
export type VerificationLabel = "supported" | "contradicted" | "unverifiable";
export type VerifierProvider = "gemini" | "openai" | "deepseek";
export type VerifierSeatStatus = "completed" | "unconfigured" | "error";
export type EvidenceSourceType = "tavily" | "sec_edgar" | "wikipedia" | "duckduckgo";
export type NumericMatchStatus = "exact" | "close" | "mismatch" | "none";
export type VerificationMode = "multi_llm_panel" | "single_llm" | "evidence_only";
export type ReliabilityTier = "high" | "medium" | "low";
export type ConsistencyStatus = "consistent" | "contradiction" | "warning";
export type ConsistencyCheckType =
  | "cross_modal_match"
  | "cross_modal_conflict"
  | "quarterly_rollup_match"
  | "quarterly_rollup_conflict";
export type ConsistencySeverity = "none" | "low" | "medium" | "high";

export interface BoundingBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface ExtractedTextBlock {
  element_id: string;
  page_number: number;
  text: string;
  bbox: BoundingBox | null;
  is_scanned_page: boolean;
  extraction_confidence: number;
}

export interface ExtractedTable {
  element_id: string;
  page_number: number;
  headers: string[];
  rows: string[][];
  markdown: string;
  bbox: BoundingBox | null;
  extraction_confidence: number;
}

export interface ChartDataPoint {
  label: string;
  series?: string | null;
  value: number | string;
  unit?: string | null;
}

export interface ExtractedVisual {
  element_id: string;
  page_number: number;
  image_path: string;
  image_url: string;
  width: number;
  height: number;
  bbox: BoundingBox | null;
  visual_type: string;
  ocr_text: string;
  ocr_confidence: number;
  chart_title: string | null;
  data_points: ChartDataPoint[];
  summary: string | null;
  extraction_confidence: number;
  extraction_method: string;
}

export interface AtomicClaim {
  claim_id: string;
  report_id: string;
  claim_text: string;
  modality: Modality;
  source_element_id: string;
  page_number: number;
  bbox: BoundingBox | null;
  entity: string | null;
  metric: string | null;
  value: string | null;
  unit: string | null;
  period: string | null;
  extraction_confidence: number;
  extraction_method: string;
}

export interface EvidenceItem {
  evidence_id: string;
  source_type: EvidenceSourceType;
  title: string;
  url: string;
  domain: string;
  snippet: string;
  published_date: string | null;
  authority_score: number;
  relevance_score: number;
  numeric_match: NumericMatchStatus;
}

export interface VerifierVote {
  provider: VerifierProvider;
  model: string;
  status: VerifierSeatStatus;
  verdict: VerificationLabel | null;
  confidence: number | null;
  rationale: string;
  cited_evidence_ids: string[];
  latency_ms: number | null;
  error_message: string | null;
}

export interface ConfidenceBreakdown {
  extraction_certainty: number;
  evidence_quality: number;
  panel_agreement: number;
  panel_confidence: number;
  uncertainty_penalty: number;
  calibrated_confidence: number;
  reliability_tier: ReliabilityTier;
  explanation: string;
}

export interface ClaimVerification {
  claim_id: string;
  final_verdict: VerificationLabel;
  verification_mode: VerificationMode;
  retrieval_query: string;
  evidence: EvidenceItem[];
  verifier_votes: VerifierVote[];
  confidence: ConfidenceBreakdown;
  verified_at: string;
}

export interface VerificationSummary {
  verified_at: string;
  total_claims_verified: number;
  verdict_counts: Record<string, number>;
  mean_calibrated_confidence: number;
  mean_extraction_certainty: number;
  mean_panel_agreement: number;
  active_providers: string[];
  retrieval_sources_used: string[];
  total_evidence_items: number;
}

export interface ClaimComparisonRef {
  claim_id: string;
  modality: Modality;
  page_number: number;
  source_element_id: string;
  claim_text: string;
  parsed_value: number;
  display_value: string;
  extraction_confidence: number;
}

export interface ConsistencyFinding {
  finding_id: string;
  check_type: ConsistencyCheckType;
  status: ConsistencyStatus;
  severity: ConsistencySeverity;
  metric: string;
  period: string;
  modalities: Modality[];
  claims: ClaimComparisonRef[];
  relative_difference_pct: number;
  absolute_difference: number;
  expected_value: number | null;
  observed_value: number | null;
  pair_extraction_certainty: number;
  finding_confidence: number;
  possible_ocr_artifact: boolean;
  explanation: string;
}

export interface ConsistencySummary {
  checked_at: string;
  total_findings: number;
  consistent_count: number;
  contradiction_count: number;
  warning_count: number;
  cross_modal_pairs_checked: number;
  rollup_checks_performed: number;
  consistency_score: number;
  flagged_claim_ids: string[];
}

export interface VerifyReportOptions {
  claim_ids?: string[];
  max_claims?: number;
  enable_external_retrieval?: boolean;
}

export interface ReportSummaryStats {
  total_text_blocks?: number;
  total_tables?: number;
  total_visuals?: number;
  total_claims?: number;
  modality_counts?: Record<string, number>;
  mean_extraction_confidence?: number;
  claim_extraction_methods?: string[];
  visual_extraction_methods?: string[];
}

export interface IngestedReport {
  report_id: string;
  filename: string;
  created_at: string;
  page_count: number;
  text_blocks: ExtractedTextBlock[];
  tables: ExtractedTable[];
  visuals: ExtractedVisual[];
  claims: AtomicClaim[];
  verifications: ClaimVerification[];
  verification_summary: VerificationSummary | null;
  consistency_findings: ConsistencyFinding[];
  consistency_summary: ConsistencySummary | null;
  summary_stats: ReportSummaryStats;
  warnings: string[];
}

export interface ReportSummaryItem {
  report_id: string;
  filename: string;
  created_at: string;
  page_count: number;
  total_claims: number;
  modality_counts: Record<string, number>;
  mean_extraction_confidence: number;
  is_verified: boolean;
  verdict_counts: Record<string, number>;
  mean_calibrated_confidence: number | null;
  consistency_score: number | null;
  contradiction_count: number;
}

export interface HealthResponse {
  status: string;
  phase: number;
  capabilities: {
    gemini_configured: boolean;
    openai_configured: boolean;
    deepseek_configured: boolean;
    tavily_configured?: boolean;
    gemini_model: string;
    openai_model?: string;
    deepseek_model?: string;
    ocr_engine: string;
    active_verifier_providers?: string[];
    active_verifier_count?: number;
    retrieval_sources?: string[];
    cross_modal_consistency?: boolean;
    benchmark_suite?: boolean;
  };
}

export interface BenchmarkCaseResult {
  case_id: string;
  title: string;
  category: string;
  description: string;
  claim_count: number;
  expected_contradictions: number;
  detected_contradictions: number;
  expected_rollup_conflict: boolean;
  detected_rollup_conflict: boolean;
  expected_ocr_artifact: boolean;
  detected_ocr_artifact: boolean;
  consistency_score: number;
  passed: boolean;
  latency_ms: number;
}

export interface CalibrationScenarioResult {
  scenario_id: string;
  title: string;
  extraction_confidence: number;
  expected_verdict: VerificationLabel;
  predicted_verdict: VerificationLabel;
  expected_tier: ReliabilityTier;
  predicted_tier: ReliabilityTier;
  calibrated_confidence: number;
  panel_agreement: number;
  brier_error: number;
  verdict_correct: boolean;
  tier_correct: boolean;
  passed: boolean;
}

export interface BenchmarkMetrics {
  total_cases: number;
  cases_passed: number;
  case_pass_rate: number;
  conflict_precision: number;
  conflict_recall: number;
  conflict_f1: number;
  false_positive_rate: number;
  rollup_accuracy: number;
  ocr_artifact_recall: number;
  calibration_scenarios_total: number;
  calibration_verdict_accuracy: number;
  calibration_brier_score: number;
  calibration_ece: number;
  ocr_confidence_dampening: number;
}

export interface BenchmarkRunResult {
  benchmark_version: string;
  name: string;
  description: string;
  executed_at: string;
  metrics: BenchmarkMetrics;
  cross_modal_results: BenchmarkCaseResult[];
  calibration_results: CalibrationScenarioResult[];
}

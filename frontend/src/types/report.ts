export type Modality = "text" | "table" | "chart";
export type VerificationLabel = "supported" | "contradicted" | "unverifiable";
export type VerifierProvider = "gemini" | "openai" | "deepseek";
export type VerifierSeatStatus = "completed" | "unconfigured" | "error";
export type EvidenceSourceType = "tavily" | "sec_edgar" | "wikipedia" | "duckduckgo";
export type NumericMatchStatus = "exact" | "close" | "mismatch" | "none";
export type VerificationMode = "multi_llm_panel" | "single_llm" | "evidence_only";
export type ReliabilityTier = "high" | "medium" | "low";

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
  };
}

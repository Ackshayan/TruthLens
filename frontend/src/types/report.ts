export type Modality = "text" | "table" | "chart";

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
}

export interface HealthResponse {
  status: string;
  phase: number;
  capabilities: {
    gemini_configured: boolean;
    openai_configured: boolean;
    deepseek_configured: boolean;
    gemini_model: string;
    ocr_engine: string;
  };
}

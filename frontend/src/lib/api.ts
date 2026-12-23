import type {
  BenchmarkRunResult,
  HealthResponse,
  IngestedReport,
  ReportSummaryItem,
  VerifyReportOptions,
} from "@/types/report";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

async function parseError(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (data?.detail) return data.detail;
  } catch {
    // ignore JSON parse error
  }
  return `Request failed with status ${response.status}`;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as HealthResponse;
}

export async function fetchReports(): Promise<ReportSummaryItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/reports`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as ReportSummaryItem[];
}

export async function fetchReport(reportId: string): Promise<IngestedReport> {
  const res = await fetch(`${API_BASE_URL}/api/reports/${reportId}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function ingestPdfFile(file: File): Promise<IngestedReport> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/api/reports/ingest`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function ingestSampleReport(): Promise<IngestedReport> {
  const res = await fetch(`${API_BASE_URL}/api/reports/ingest-sample`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function verifyReport(
  reportId: string,
  options: VerifyReportOptions = {}
): Promise<IngestedReport> {
  const res = await fetch(`${API_BASE_URL}/api/reports/${reportId}/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(options),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function verifySingleClaim(
  reportId: string,
  claimId: string,
  enableExternalRetrieval = true
): Promise<IngestedReport> {
  const params = new URLSearchParams({
    enable_external_retrieval: String(enableExternalRetrieval),
  });
  const res = await fetch(
    `${API_BASE_URL}/api/reports/${reportId}/claims/${encodeURIComponent(
      claimId
    )}/verify?${params.toString()}`,
    {
      method: "POST",
    }
  );
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function checkReportConsistency(
  reportId: string
): Promise<IngestedReport> {
  const res = await fetch(
    `${API_BASE_URL}/api/reports/${reportId}/consistency`,
    {
      method: "POST",
    }
  );
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function runFullAudit(
  reportId: string,
  options: VerifyReportOptions = {}
): Promise<IngestedReport> {
  const res = await fetch(`${API_BASE_URL}/api/reports/${reportId}/audit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(options),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as IngestedReport;
}

export async function fetchLatestBenchmark(): Promise<BenchmarkRunResult> {
  const res = await fetch(`${API_BASE_URL}/api/benchmark/latest`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as BenchmarkRunResult;
}

export async function runBenchmarkSuite(): Promise<BenchmarkRunResult> {
  const res = await fetch(`${API_BASE_URL}/api/benchmark/run`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as BenchmarkRunResult;
}


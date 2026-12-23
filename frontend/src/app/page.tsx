"use client";

import { useCallback, useEffect, useState } from "react";
import { BenchmarkDashboard } from "@/components/BenchmarkDashboard";
import { ClaimExplorer } from "@/components/ClaimExplorer";
import { CrossModalAuditPanel } from "@/components/CrossModalAuditPanel";
import { ExtractedAssetsPanel } from "@/components/ExtractedAssetsPanel";
import { HeaderStatus, type WorkspaceView } from "@/components/HeaderStatus";
import { IngestionSummary } from "@/components/IngestionSummary";
import { ReportUploader } from "@/components/ReportUploader";
import {
  checkReportConsistency,
  fetchHealth,
  fetchLatestBenchmark,
  fetchReport,
  fetchReports,
  ingestPdfFile,
  ingestSampleReport,
  runBenchmarkSuite,
  runFullAudit,
  verifySingleClaim,
} from "@/lib/api";
import type {
  BenchmarkRunResult,
  HealthResponse,
  IngestedReport,
  ReportSummaryItem,
} from "@/types/report";

type AuditTab = "consistency" | "claims" | "assets";

export default function HomePage() {
  const [activeView, setActiveView] = useState<WorkspaceView>("auditor");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [reports, setReports] = useState<ReportSummaryItem[]>([]);
  const [activeReport, setActiveReport] = useState<IngestedReport | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isAuditing, setIsAuditing] = useState(false);
  const [isCheckingConsistency, setIsCheckingConsistency] = useState(false);
  const [verifyingClaimId, setVerifyingClaimId] = useState<string | null>(null);
  const [enableExternalRetrieval, setEnableExternalRetrieval] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<AuditTab>("consistency");

  const [benchmarkResult, setBenchmarkResult] =
    useState<BenchmarkRunResult | null>(null);
  const [isRunningBenchmark, setIsRunningBenchmark] = useState(false);
  const [benchmarkError, setBenchmarkError] = useState<string | null>(null);

  const loadSidebar = useCallback(async () => {
    try {
      const list = await fetchReports();
      setReports(list);
    } catch {
      // handled by health banner
    }
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((res) => {
        setHealth(res);
        setHealthError(null);
        return loadSidebar();
      })
      .catch((err: unknown) => {
        setHealth(null);
        setHealthError(
          err instanceof Error ? err.message : "Failed to reach backend API"
        );
      });
  }, [loadSidebar]);

  const handleChangeView = useCallback(
    async (view: WorkspaceView) => {
      setActiveView(view);
      if (view === "benchmark" && !benchmarkResult && health?.status === "ok") {
        setIsRunningBenchmark(true);
        setBenchmarkError(null);
        try {
          const latest = await fetchLatestBenchmark();
          setBenchmarkResult(latest);
        } catch (err: unknown) {
          setBenchmarkError(
            err instanceof Error ? err.message : "Failed to load benchmark"
          );
        } finally {
          setIsRunningBenchmark(false);
        }
      }
    },
    [benchmarkResult, health]
  );

  const handleRunBenchmark = async () => {
    setIsRunningBenchmark(true);
    setBenchmarkError(null);
    try {
      const fresh = await runBenchmarkSuite();
      setBenchmarkResult(fresh);
    } catch (err: unknown) {
      setBenchmarkError(
        err instanceof Error ? err.message : "Benchmark execution failed"
      );
    } finally {
      setIsRunningBenchmark(false);
    }
  };

  const chooseInitialTab = (report: IngestedReport): AuditTab => {
    if ((report.consistency_summary?.contradiction_count ?? 0) > 0) {
      return "consistency";
    }
    return "claims";
  };

  const handleUploadFile = async (file: File) => {
    setIsLoading(true);
    setError(null);
    try {
      const ingested = await ingestPdfFile(file);
      setActiveReport(ingested);
      setActiveTab(chooseInitialTab(ingested));
      await loadSidebar();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setIsLoading(false);
    }
  };

  const handleRunSample = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const ingested = await ingestSampleReport();
      setActiveReport(ingested);
      setActiveTab(chooseInitialTab(ingested));
      await loadSidebar();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Sample ingestion failed");
    } finally {
      setIsLoading(false);
    }
  };

  const handleSelectReport = async (reportId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const loaded = await fetchReport(reportId);
      setActiveReport(loaded);
      setActiveTab(chooseInitialTab(loaded));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load report");
    } finally {
      setIsLoading(false);
    }
  };

  const handleCheckConsistency = async () => {
    if (!activeReport) return;
    setIsCheckingConsistency(true);
    setError(null);
    try {
      const updated = await checkReportConsistency(activeReport.report_id);
      setActiveReport(updated);
      await loadSidebar();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Consistency check failed"
      );
    } finally {
      setIsCheckingConsistency(false);
    }
  };

  const handleRunFullAudit = async () => {
    if (!activeReport) return;
    setIsAuditing(true);
    setError(null);
    try {
      const audited = await runFullAudit(activeReport.report_id, {
        enable_external_retrieval: enableExternalRetrieval,
      });
      setActiveReport(audited);
      await loadSidebar();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Full report audit failed");
    } finally {
      setIsAuditing(false);
    }
  };

  const handleVerifySingleClaim = async (claimId: string) => {
    if (!activeReport) return;
    setVerifyingClaimId(claimId);
    setError(null);
    try {
      const verified = await verifySingleClaim(
        activeReport.report_id,
        claimId,
        enableExternalRetrieval
      );
      setActiveReport(verified);
      await loadSidebar();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Claim verification failed"
      );
    } finally {
      setVerifyingClaimId(null);
    }
  };

  const downloadJson = (data: unknown, filename: string) => {
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const handleExportAuditJson = () => {
    if (!activeReport) return;
    downloadJson(activeReport, `${activeReport.report_id}_audit.json`);
  };

  const handleExportBenchmarkJson = () => {
    if (!benchmarkResult) return;
    downloadJson(
      benchmarkResult,
      `truthlens_benchmark_v${benchmarkResult.benchmark_version}.json`
    );
  };

  const contradictionCount =
    activeReport?.consistency_summary?.contradiction_count ?? 0;

  return (
    <div className="min-h-screen bg-slate-50">
      <HeaderStatus
        health={health}
        healthError={healthError}
        activeView={activeView}
        onChangeView={handleChangeView}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
        {activeView === "benchmark" ? (
          <BenchmarkDashboard
            result={benchmarkResult}
            isRunning={isRunningBenchmark}
            error={benchmarkError}
            onRunBenchmark={handleRunBenchmark}
            onExportBenchmarkJson={handleExportBenchmarkJson}
          />
        ) : (
          <>
            <ReportUploader
              isLoading={isLoading}
              onUploadFile={handleUploadFile}
              onRunSample={handleRunSample}
            />

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                {error}
              </div>
            )}

            <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
              <aside className="rounded-xl border border-slate-200 bg-white p-4 lg:self-start">
                <h3 className="px-2 text-xs font-semibold text-slate-500">
                  Recent Reports
                </h3>
                {reports.length === 0 ? (
                  <p className="mt-3 px-2 text-xs text-slate-400">
                    No reports ingested yet. Upload a PDF or click{" "}
                    <strong>Try Sample Finance PDF</strong>.
                  </p>
                ) : (
                  <ul className="mt-3 space-y-1.5">
                    {reports.map((item) => {
                      const isActive =
                        activeReport?.report_id === item.report_id;
                      return (
                        <li key={item.report_id}>
                          <button
                            type="button"
                            onClick={() => handleSelectReport(item.report_id)}
                            className={`w-full rounded-lg px-3 py-2.5 text-left transition ${
                              isActive
                                ? "bg-slate-900 text-white"
                                : "bg-slate-50 text-slate-800 hover:bg-slate-100"
                            }`}
                          >
                            <p className="truncate text-xs font-semibold">
                              {item.filename}
                            </p>
                            <p
                              className={`mt-1 text-[11px] tabular-nums ${
                                isActive ? "text-slate-300" : "text-slate-500"
                              }`}
                            >
                              {item.total_claims} claims
                              {item.contradiction_count > 0
                                ? ` · ${item.contradiction_count} conflict${
                                    item.contradiction_count === 1 ? "" : "s"
                                  }`
                                : item.is_verified &&
                                  item.mean_calibrated_confidence !== null
                                ? ` · ${Math.round(
                                    item.mean_calibrated_confidence * 100
                                  )}% calibrated`
                                : ` · ${Math.round(
                                    item.mean_extraction_confidence * 100
                                  )}% OCR`}
                            </p>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </aside>

              <div className="min-w-0 space-y-6">
                {!activeReport ? (
                  <div className="rounded-xl border border-slate-200 bg-white p-8">
                    <h3 className="text-base font-semibold text-slate-900">
                      Multimodal Financial Report Audit Pipeline
                    </h3>
                    <p className="mt-1 text-xs text-slate-500">
                      Upload any finance PDF or launch the built-in Acme FY2025
                      sample to walk through all four audit stages.
                    </p>

                    <div className="mt-6 grid gap-4 md:grid-cols-3">
                      <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-4">
                        <p className="text-xs font-semibold text-slate-900">
                          01. Multimodal Extraction
                        </p>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">
                          Parses narrative text, ruled tables, and embedded
                          charts into one provenance schema with OCR certainty
                          scores.
                        </p>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-4">
                        <p className="text-xs font-semibold text-slate-900">
                          02. Cross-Modal &amp; Roll-Up Audit
                        </p>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">
                          Detects contradictions across text, tables, and charts
                          plus Q1–Q4 arithmetic roll-ups while flagging low-OCR
                          artifacts.
                        </p>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-4">
                        <p className="text-xs font-semibold text-slate-900">
                          03. 3-LLM External Verification
                        </p>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">
                          Retrieves SEC EDGAR, web, and Wikipedia evidence,
                          polls Gemini, OpenAI, and DeepSeek, and calibrates
                          final confidence.
                        </p>
                      </div>
                    </div>

                    <div className="mt-6 flex flex-wrap items-center gap-3">
                      <button
                        type="button"
                        disabled={isLoading}
                        onClick={handleRunSample}
                        className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-slate-800 disabled:opacity-60"
                      >
                        {isLoading
                          ? "Processing Sample..."
                          : "Audit Sample Finance PDF"}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleChangeView("benchmark")}
                        className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
                      >
                        Open Finance Evaluation Benchmark
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <IngestionSummary
                      report={activeReport}
                      isAuditing={isAuditing}
                      isCheckingConsistency={isCheckingConsistency}
                      enableExternalRetrieval={enableExternalRetrieval}
                      onToggleExternalRetrieval={setEnableExternalRetrieval}
                      onCheckConsistency={handleCheckConsistency}
                      onRunFullAudit={handleRunFullAudit}
                      onExportAuditJson={handleExportAuditJson}
                    />

                    <div className="flex items-center gap-2 overflow-x-auto border-b border-slate-200">
                      <button
                        type="button"
                        onClick={() => setActiveTab("consistency")}
                        className={`border-b-2 px-4 py-2 text-sm font-medium transition whitespace-nowrap shrink-0 ${
                          activeTab === "consistency"
                            ? "border-slate-900 text-slate-900"
                            : "border-transparent text-slate-500 hover:text-slate-800"
                        }`}
                      >
                        Cross-Modal Audit (
                        {activeReport.consistency_findings?.length ?? 0})
                        {contradictionCount > 0 && (
                          <span className="ml-1.5 text-xs font-semibold text-rose-700">
                            · {contradictionCount} conflict
                            {contradictionCount === 1 ? "" : "s"}
                          </span>
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveTab("claims")}
                        className={`border-b-2 px-4 py-2 text-sm font-medium transition whitespace-nowrap shrink-0 ${
                          activeTab === "claims"
                            ? "border-slate-900 text-slate-900"
                            : "border-transparent text-slate-500 hover:text-slate-800"
                        }`}
                      >
                        Atomic Claims ({activeReport.claims.length})
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveTab("assets")}
                        className={`border-b-2 px-4 py-2 text-sm font-medium transition whitespace-nowrap shrink-0 ${
                          activeTab === "assets"
                            ? "border-slate-900 text-slate-900"
                            : "border-transparent text-slate-500 hover:text-slate-800"
                        }`}
                      >
                        Charts &amp; Tables (
                        {activeReport.visuals.length +
                          activeReport.tables.length}
                        )
                      </button>
                    </div>

                    {activeTab === "consistency" ? (
                      <CrossModalAuditPanel
                        findings={activeReport.consistency_findings ?? []}
                        summary={activeReport.consistency_summary ?? null}
                        verifications={activeReport.verifications ?? []}
                        totalClaims={activeReport.claims.length}
                        isChecking={isCheckingConsistency}
                        onRunConsistency={handleCheckConsistency}
                      />
                    ) : activeTab === "claims" ? (
                      <ClaimExplorer
                        claims={activeReport.claims}
                        verifications={activeReport.verifications ?? []}
                        consistencyFindings={
                          activeReport.consistency_findings ?? []
                        }
                        flaggedClaimIds={
                          activeReport.consistency_summary?.flagged_claim_ids ??
                          []
                        }
                        verifyingClaimId={verifyingClaimId}
                        isBatchVerifying={isAuditing}
                        onVerifyClaim={handleVerifySingleClaim}
                      />
                    ) : (
                      <ExtractedAssetsPanel
                        visuals={activeReport.visuals}
                        tables={activeReport.tables}
                      />
                    )}
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

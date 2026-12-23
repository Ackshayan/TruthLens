"use client";

import { useCallback, useEffect, useState } from "react";
import { ClaimExplorer } from "@/components/ClaimExplorer";
import { ExtractedAssetsPanel } from "@/components/ExtractedAssetsPanel";
import { HeaderStatus } from "@/components/HeaderStatus";
import { IngestionSummary } from "@/components/IngestionSummary";
import { ReportUploader } from "@/components/ReportUploader";
import {
  fetchHealth,
  fetchReport,
  fetchReports,
  ingestPdfFile,
  ingestSampleReport,
  verifyReport,
  verifySingleClaim,
} from "@/lib/api";
import type {
  HealthResponse,
  IngestedReport,
  ReportSummaryItem,
} from "@/types/report";

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [reports, setReports] = useState<ReportSummaryItem[]>([]);
  const [activeReport, setActiveReport] = useState<IngestedReport | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [verifyingClaimId, setVerifyingClaimId] = useState<string | null>(null);
  const [enableExternalRetrieval, setEnableExternalRetrieval] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"claims" | "assets">("claims");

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

  const handleUploadFile = async (file: File) => {
    setIsLoading(true);
    setError(null);
    try {
      const ingested = await ingestPdfFile(file);
      setActiveReport(ingested);
      setActiveTab("claims");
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
      setActiveTab("claims");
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
      setActiveTab("claims");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load report");
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerifyReport = async () => {
    if (!activeReport) return;
    setIsVerifying(true);
    setError(null);
    try {
      const verified = await verifyReport(activeReport.report_id, {
        enable_external_retrieval: enableExternalRetrieval,
      });
      setActiveReport(verified);
      await loadSidebar();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Report verification failed"
      );
    } finally {
      setIsVerifying(false);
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

  return (
    <div className="min-h-screen bg-slate-50">
      <HeaderStatus health={health} healthError={healthError} />

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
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
                  const isActive = activeReport?.report_id === item.report_id;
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
                          {item.total_claims} claims ·{" "}
                          {item.is_verified &&
                          item.mean_calibrated_confidence !== null
                            ? `${Math.round(
                                item.mean_calibrated_confidence * 100
                              )}% calibrated`
                            : `${Math.round(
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
              <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
                <p className="text-sm font-medium text-slate-700">
                  No report selected
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Ingest a PDF above to extract atomic claims and run Phase 2
                  external retrieval + 3-LLM panel verification.
                </p>
              </div>
            ) : (
              <>
                <IngestionSummary
                  report={activeReport}
                  isVerifying={isVerifying}
                  enableExternalRetrieval={enableExternalRetrieval}
                  onToggleExternalRetrieval={setEnableExternalRetrieval}
                  onVerifyReport={handleVerifyReport}
                />

                <div className="flex items-center gap-2 border-b border-slate-200">
                  <button
                    type="button"
                    onClick={() => setActiveTab("claims")}
                    className={`border-b-2 px-4 py-2 text-sm font-medium transition whitespace-nowrap ${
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
                    className={`border-b-2 px-4 py-2 text-sm font-medium transition whitespace-nowrap ${
                      activeTab === "assets"
                        ? "border-slate-900 text-slate-900"
                        : "border-transparent text-slate-500 hover:text-slate-800"
                    }`}
                  >
                    Charts &amp; Tables (
                    {activeReport.visuals.length + activeReport.tables.length})
                  </button>
                </div>

                {activeTab === "claims" ? (
                  <ClaimExplorer
                    claims={activeReport.claims}
                    verifications={activeReport.verifications ?? []}
                    verifyingClaimId={verifyingClaimId}
                    isBatchVerifying={isVerifying}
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
      </main>
    </div>
  );
}

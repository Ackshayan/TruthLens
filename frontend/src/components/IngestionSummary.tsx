"use client";

import type { IngestedReport } from "@/types/report";

interface IngestionSummaryProps {
  report: IngestedReport;
  isVerifying: boolean;
  enableExternalRetrieval: boolean;
  onToggleExternalRetrieval: (enabled: boolean) => void;
  onVerifyReport: () => void;
}

export function IngestionSummary({
  report,
  isVerifying,
  enableExternalRetrieval,
  onToggleExternalRetrieval,
  onVerifyReport,
}: IngestionSummaryProps) {
  const stats = report.summary_stats || {};
  const counts = stats.modality_counts || { text: 0, table: 0, chart: 0 };
  const totalClaims = stats.total_claims ?? report.claims.length;
  const meanCertainty = Math.round(
    (stats.mean_extraction_confidence ?? 0) * 100
  );

  const vSummary = report.verification_summary;
  const verdictCounts = vSummary?.verdict_counts ?? {};
  const meanCalibrated = vSummary
    ? Math.round(vSummary.mean_calibrated_confidence * 100)
    : null;
  const meanAgreement = vSummary
    ? Math.round(vSummary.mean_panel_agreement * 100)
    : null;

  const cards = [
    {
      label: "Total Atomic Claims",
      value: String(totalClaims),
      sub: `${report.page_count} page${report.page_count === 1 ? "" : "s"} · ${
        counts.text ?? 0
      }T / ${counts.table ?? 0}Tb / ${counts.chart ?? 0}C`,
      accent: "text-slate-900",
    },
    {
      label: "Extraction Certainty",
      value: `${meanCertainty}%`,
      sub: `${stats.total_tables ?? report.tables.length} table(s) · ${
        stats.total_visuals ?? report.visuals.length
      } visual(s)`,
      accent:
        meanCertainty >= 85
          ? "text-emerald-700"
          : meanCertainty >= 65
          ? "text-amber-700"
          : "text-rose-700",
    },
    {
      label: "Supported Claims",
      value: vSummary ? String(verdictCounts.supported ?? 0) : "—",
      sub: vSummary
        ? `of ${vSummary.total_claims_verified} verified`
        : "Run verification",
      accent: "text-emerald-700",
    },
    {
      label: "Contradicted / Unverifiable",
      value: vSummary
        ? `${verdictCounts.contradicted ?? 0} / ${verdictCounts.unverifiable ?? 0}`
        : "—",
      sub: vSummary
        ? `${vSummary.total_evidence_items} external citation(s)`
        : "Awaiting external audit",
      accent:
        (verdictCounts.contradicted ?? 0) > 0
          ? "text-rose-700"
          : "text-slate-700",
    },
    {
      label: "Calibrated Confidence",
      value: meanCalibrated !== null ? `${meanCalibrated}%` : "—",
      sub:
        vSummary && meanAgreement !== null
          ? vSummary.active_providers.length > 0
            ? `${meanAgreement}% agreement · ${vSummary.active_providers.length}/3 LLMs`
            : "Evidence-only mode"
          : "Propagates OCR + panel",
      accent:
        meanCalibrated === null
          ? "text-slate-400"
          : meanCalibrated >= 75
          ? "text-emerald-700"
          : meanCalibrated >= 50
          ? "text-amber-700"
          : "text-rose-700",
    },
  ];

  return (
    <section className="space-y-4">
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <h2 className="truncate text-base font-semibold text-slate-900">
            {report.filename}
          </h2>
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500">
            <span className="font-mono text-slate-600">{report.report_id}</span>
            <span aria-hidden="true">·</span>
            <span>Ingested {new Date(report.created_at).toLocaleString()}</span>
            {vSummary && (
              <>
                <span aria-hidden="true">·</span>
                <span>
                  Verified {new Date(vSummary.verified_at).toLocaleTimeString()}
                </span>
              </>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 shrink-0">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-600 select-none whitespace-nowrap">
            <input
              type="checkbox"
              checked={enableExternalRetrieval}
              onChange={(e) => onToggleExternalRetrieval(e.target.checked)}
              disabled={isVerifying}
              className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900 focus:ring-slate-900"
            />
            External Retrieval
          </label>

          <button
            type="button"
            disabled={isVerifying || report.claims.length === 0}
            onClick={onVerifyReport}
            className="inline-flex items-center justify-center rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0"
          >
            {isVerifying
              ? "Verifying Claims..."
              : vSummary
              ? "Re-verify All Claims"
              : "Run Phase 2 Verification"}
          </button>
        </div>
      </div>

      {report.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <p className="font-semibold">Extraction Warnings</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4">
            {report.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {cards.map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-slate-200 bg-white p-4"
          >
            <p className="text-xs font-medium text-slate-500">{card.label}</p>
            <p
              className={`mt-1 text-2xl font-semibold tracking-tight tabular-nums ${card.accent}`}
            >
              {card.value}
            </p>
            <p className="mt-0.5 text-xs text-slate-400">{card.sub}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

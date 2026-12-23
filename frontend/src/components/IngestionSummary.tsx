"use client";

import type { IngestedReport } from "@/types/report";

interface IngestionSummaryProps {
  report: IngestedReport;
  isAuditing: boolean;
  isCheckingConsistency: boolean;
  enableExternalRetrieval: boolean;
  onToggleExternalRetrieval: (enabled: boolean) => void;
  onCheckConsistency: () => void;
  onRunFullAudit: () => void;
  onExportAuditJson: () => void;
}

export function IngestionSummary({
  report,
  isAuditing,
  isCheckingConsistency,
  enableExternalRetrieval,
  onToggleExternalRetrieval,
  onCheckConsistency,
  onRunFullAudit,
  onExportAuditJson,
}: IngestionSummaryProps) {
  const stats = report.summary_stats || {};
  const counts = stats.modality_counts || { text: 0, table: 0, chart: 0 };
  const totalClaims = stats.total_claims ?? report.claims.length;
  const meanCertainty = Math.round(
    (stats.mean_extraction_confidence ?? 0) * 100
  );

  const cSummary = report.consistency_summary;
  const consistencyPct = cSummary
    ? Math.round(cSummary.consistency_score * 100)
    : null;
  const conflicts = cSummary?.contradiction_count ?? 0;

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
      label: "Cross-Modal Consistency",
      value: consistencyPct !== null ? `${consistencyPct}%` : "—",
      sub: cSummary
        ? conflicts > 0
          ? `${conflicts} conflict${conflicts === 1 ? "" : "s"} · ${
              cSummary.consistent_count
            } match${cSummary.consistent_count === 1 ? "" : "es"}`
          : `${cSummary.consistent_count} verified match${
              cSummary.consistent_count === 1 ? "" : "es"
            }`
        : "Not checked",
      accent:
        consistencyPct === null
          ? "text-slate-400"
          : conflicts > 0
          ? "text-rose-700"
          : "text-emerald-700",
    },
    {
      label: "External Verdicts",
      value: vSummary
        ? `${verdictCounts.supported ?? 0} / ${verdictCounts.contradicted ?? 0} / ${
            verdictCounts.unverifiable ?? 0
          }`
        : "—",
      sub: vSummary
        ? `Sup / Con / Unv · ${vSummary.total_evidence_items} cite(s)`
        : "Run full audit",
      accent:
        (verdictCounts.contradicted ?? 0) > 0
          ? "text-rose-700"
          : vSummary
          ? "text-slate-900"
          : "text-slate-400",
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
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-5 lg:flex-row lg:items-center lg:justify-between">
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
                  Audited {new Date(vSummary.verified_at).toLocaleTimeString()}
                </span>
              </>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <label className="inline-flex cursor-pointer items-center gap-2 pr-1 text-xs text-slate-600 select-none whitespace-nowrap">
            <input
              type="checkbox"
              checked={enableExternalRetrieval}
              onChange={(e) => onToggleExternalRetrieval(e.target.checked)}
              disabled={isAuditing}
              className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900 focus:ring-slate-900"
            />
            External Retrieval
          </label>

          <button
            type="button"
            disabled={isCheckingConsistency || isAuditing}
            onClick={onCheckConsistency}
            className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0"
          >
            {isCheckingConsistency ? "Checking..." : "Check Consistency"}
          </button>

          <button
            type="button"
            onClick={onExportAuditJson}
            className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50 whitespace-nowrap shrink-0"
          >
            Export Audit JSON
          </button>

          <button
            type="button"
            disabled={isAuditing || report.claims.length === 0}
            onClick={onRunFullAudit}
            className="inline-flex items-center justify-center rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0"
          >
            {isAuditing
              ? "Running Dual Audit..."
              : vSummary
              ? "Re-run Full Audit"
              : "Run Full Audit"}
          </button>
        </div>
      </div>

      {cSummary && conflicts > 0 && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900">
          <span className="font-semibold">
            {conflicts} internal cross-modal contradiction
            {conflicts === 1 ? "" : "s"} detected:
          </span>{" "}
          {report.consistency_findings[0]?.explanation}
        </div>
      )}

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

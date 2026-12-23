"use client";

import type { IngestedReport } from "@/types/report";

interface IngestionSummaryProps {
  report: IngestedReport;
}

export function IngestionSummary({ report }: IngestionSummaryProps) {
  const stats = report.summary_stats || {};
  const counts = stats.modality_counts || { text: 0, table: 0, chart: 0 };
  const totalClaims = stats.total_claims ?? report.claims.length;
  const meanCertainty = Math.round(
    (stats.mean_extraction_confidence ?? 0) * 100
  );

  const cards = [
    {
      label: "Total Atomic Claims",
      value: totalClaims,
      sub: `${report.page_count} page${report.page_count === 1 ? "" : "s"} analyzed`,
      accent: "text-slate-900",
    },
    {
      label: "Text Claims",
      value: counts.text ?? 0,
      sub: `${stats.total_text_blocks ?? report.text_blocks.length} text block(s)`,
      accent: "text-blue-700",
    },
    {
      label: "Table Claims",
      value: counts.table ?? 0,
      sub: `${stats.total_tables ?? report.tables.length} table(s)`,
      accent: "text-emerald-700",
    },
    {
      label: "Chart Claims",
      value: counts.chart ?? 0,
      sub: `${stats.total_visuals ?? report.visuals.length} visual(s)`,
      accent: "text-amber-700",
    },
    {
      label: "Mean Extraction Certainty",
      value: `${meanCertainty}%`,
      sub: "Propagated to claims",
      accent:
        meanCertainty >= 85
          ? "text-emerald-700"
          : meanCertainty >= 65
          ? "text-amber-700"
          : "text-rose-700",
    },
  ];

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            {report.filename}
          </h2>
          <p className="text-xs text-slate-500">
            Report ID: <code className="font-mono">{report.report_id}</code> ·
            Ingested {new Date(report.created_at).toLocaleString()}
          </p>
        </div>
        {stats.claim_extraction_methods && (
          <div className="flex flex-wrap gap-1.5">
            {stats.claim_extraction_methods.map((method) => (
              <span
                key={method}
                className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-600"
              >
                {method}
              </span>
            ))}
          </div>
        )}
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
            className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <p className="text-xs font-medium text-slate-500">{card.label}</p>
            <p className={`mt-1 text-2xl font-bold tracking-tight ${card.accent}`}>
              {card.value}
            </p>
            <p className="mt-0.5 text-xs text-slate-400">{card.sub}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

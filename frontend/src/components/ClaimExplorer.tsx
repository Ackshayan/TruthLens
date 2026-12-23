"use client";

import { useMemo, useState } from "react";
import type { AtomicClaim, Modality } from "@/types/report";

interface ClaimExplorerProps {
  claims: AtomicClaim[];
}

const MODALITY_STYLES: Record<Modality, string> = {
  text: "bg-blue-50 text-blue-700 ring-blue-200",
  table: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  chart: "bg-amber-50 text-amber-800 ring-amber-200",
};

function certaintyBarColor(pct: number): string {
  if (pct >= 85) return "bg-emerald-500";
  if (pct >= 65) return "bg-amber-500";
  return "bg-rose-500";
}

export function ClaimExplorer({ claims }: ClaimExplorerProps) {
  const [filter, setFilter] = useState<"all" | Modality>("all");
  const [query, setQuery] = useState("");

  const counts = useMemo(() => {
    const map: Record<string, number> = { all: claims.length, text: 0, table: 0, chart: 0 };
    for (const c of claims) {
      map[c.modality] = (map[c.modality] ?? 0) + 1;
    }
    return map;
  }, [claims]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return claims.filter((c) => {
      if (filter !== "all" && c.modality !== filter) return false;
      if (!q) return true;
      return (
        c.claim_text.toLowerCase().includes(q) ||
        (c.metric ?? "").toLowerCase().includes(q) ||
        (c.entity ?? "").toLowerCase().includes(q) ||
        (c.period ?? "").toLowerCase().includes(q) ||
        (c.value ?? "").toLowerCase().includes(q)
      );
    });
  }, [claims, filter, query]);

  const pills: Array<{ id: "all" | Modality; label: string }> = [
    { id: "all", label: `All (${counts.all})` },
    { id: "text", label: `Text (${counts.text})` },
    { id: "table", label: `Table (${counts.table})` },
    { id: "chart", label: `Chart (${counts.chart})` },
  ];

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Unified Atomic Claims
          </h3>
          <p className="text-xs text-slate-500">
            Every extracted claim shares one provenance schema across text,
            tables, and charts.
          </p>
        </div>

        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search claims, metrics, periods..."
          className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none sm:w-64"
        />
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {pills.map((pill) => {
          const active = filter === pill.id;
          return (
            <button
              key={pill.id}
              type="button"
              onClick={() => setFilter(pill.id)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                active
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {pill.label}
            </button>
          );
        })}
      </div>

      <div className="mt-4 space-y-3">
        {filtered.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 py-8 text-center text-sm text-slate-400">
            No claims match the current filter.
          </p>
        ) : (
          filtered.map((claim) => {
            const certaintyPct = Math.round(claim.extraction_confidence * 100);
            return (
              <article
                key={claim.claim_id}
                className="rounded-xl border border-slate-200 bg-slate-50/40 p-4 transition hover:border-slate-300 hover:bg-white"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ring-1 ring-inset ${
                        MODALITY_STYLES[claim.modality]
                      }`}
                    >
                      {claim.modality}
                    </span>
                    <span className="font-mono text-[11px] text-slate-400">
                      {claim.claim_id}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">
                      Page {claim.page_number}
                    </span>
                    <span className="font-mono text-[11px] text-slate-400">
                      {claim.source_element_id}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-slate-500">
                      Extraction Certainty
                    </span>
                    <div className="h-2 w-20 overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full rounded-full ${certaintyBarColor(
                          certaintyPct
                        )}`}
                        style={{ width: `${certaintyPct}%` }}
                      />
                    </div>
                    <span className="w-9 text-right text-xs font-semibold tabular-nums text-slate-700">
                      {certaintyPct}%
                    </span>
                  </div>
                </div>

                <p className="mt-2.5 text-sm leading-relaxed text-slate-800">
                  {claim.claim_text}
                </p>

                <div className="mt-2.5 flex flex-wrap gap-1.5 text-[11px]">
                  {claim.entity && (
                    <span className="rounded-md bg-white px-2 py-0.5 text-slate-600 ring-1 ring-slate-200">
                      Entity: <strong>{claim.entity}</strong>
                    </span>
                  )}
                  {claim.metric && (
                    <span className="rounded-md bg-white px-2 py-0.5 text-slate-600 ring-1 ring-slate-200">
                      Metric: <strong>{claim.metric}</strong>
                    </span>
                  )}
                  {claim.value && (
                    <span className="rounded-md bg-white px-2 py-0.5 text-slate-600 ring-1 ring-slate-200">
                      Value: <strong>{claim.value}</strong>
                    </span>
                  )}
                  {claim.unit && (
                    <span className="rounded-md bg-white px-2 py-0.5 text-slate-600 ring-1 ring-slate-200">
                      Unit: <strong>{claim.unit}</strong>
                    </span>
                  )}
                  {claim.period && (
                    <span className="rounded-md bg-white px-2 py-0.5 text-slate-600 ring-1 ring-slate-200">
                      Period: <strong>{claim.period}</strong>
                    </span>
                  )}
                </div>
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}

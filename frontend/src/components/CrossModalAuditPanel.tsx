"use client";

import { useMemo, useState } from "react";
import type {
  ClaimVerification,
  ConsistencyFinding,
  ConsistencyStatus,
  ConsistencySummary,
  Modality,
} from "@/types/report";

interface CrossModalAuditPanelProps {
  findings: ConsistencyFinding[];
  summary: ConsistencySummary | null;
  verifications: ClaimVerification[];
  totalClaims: number;
  isChecking: boolean;
  onRunConsistency: () => void;
}

const STATUS_LABELS: Record<ConsistencyStatus, string> = {
  contradiction: "Contradiction",
  warning: "Variance Warning",
  consistent: "Consistent",
};

const STATUS_COLORS: Record<ConsistencyStatus, string> = {
  contradiction: "text-rose-700",
  warning: "text-amber-700",
  consistent: "text-emerald-700",
};

const MODALITY_LABELS: Record<Modality, string> = {
  text: "Text",
  table: "Table",
  chart: "Chart",
};

const MODALITY_COLORS: Record<Modality, string> = {
  text: "text-blue-700",
  table: "text-emerald-700",
  chart: "text-amber-700",
};

const CHECK_TYPE_LABELS: Record<ConsistencyFinding["check_type"], string> = {
  cross_modal_conflict: "Cross-Modal Pair",
  cross_modal_match: "Cross-Modal Pair",
  quarterly_rollup_conflict: "Quarterly Roll-Up",
  quarterly_rollup_match: "Quarterly Roll-Up",
};

export function CrossModalAuditPanel({
  findings,
  summary,
  verifications,
  totalClaims,
  isChecking,
  onRunConsistency,
}: CrossModalAuditPanelProps) {
  const [filter, setFilter] = useState<"all" | ConsistencyStatus>("all");

  const counts = useMemo(() => {
    const map = {
      all: findings.length,
      contradiction: 0,
      warning: 0,
      consistent: 0,
    };
    for (const f of findings) {
      map[f.status] += 1;
    }
    return map;
  }, [findings]);

  const filtered = useMemo(() => {
    if (filter === "all") return findings;
    return findings.filter((f) => f.status === filter);
  }, [findings, filter]);

  // Dual-audit synthesis counts (internal cross-modal x external verification)
  const dualMatrix = useMemo(() => {
    const flaggedSet = new Set(summary?.flagged_claim_ids ?? []);
    const verifiedMap = new Map(verifications.map((v) => [v.claim_id, v]));

    let dualVerified = 0;
    let internalConflictOnly = 0;
    let externalContradicted = 0;
    let needsReview = 0;

    for (const v of verifications) {
      const hasConflict = flaggedSet.has(v.claim_id);
      if (v.final_verdict === "contradicted") {
        externalContradicted += 1;
      } else if (hasConflict) {
        internalConflictOnly += 1;
      } else if (v.final_verdict === "supported") {
        dualVerified += 1;
      } else {
        needsReview += 1;
      }
    }

    // Also include unverified claims that have internal conflicts
    for (const cid of flaggedSet) {
      if (!verifiedMap.has(cid)) {
        internalConflictOnly += 1;
      }
    }

    return {
      dualVerified,
      internalConflictOnly,
      externalContradicted,
      needsReview,
      unverifiedCount: Math.max(0, totalClaims - verifications.length),
    };
  }, [summary, verifications, totalClaims]);

  const tabs: Array<{ id: "all" | ConsistencyStatus; label: string }> = [
    { id: "all", label: `All Checks (${counts.all})` },
    { id: "contradiction", label: `Contradictions (${counts.contradiction})` },
    { id: "warning", label: `Warnings (${counts.warning})` },
    { id: "consistent", label: `Consistent (${counts.consistent})` },
  ];

  return (
    <div className="space-y-6">
      {/* Dual-Audit Synthesis Strip */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Dual-Audit Synthesis
            </h3>
            <p className="text-xs text-slate-500">
              Combines internal cross-modal consistency (text vs. tables vs.
              charts &amp; quarterly roll-ups) with Phase 2 external verification.
            </p>
          </div>
          <button
            type="button"
            disabled={isChecking}
            onClick={onRunConsistency}
            className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 transition hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0"
          >
            {isChecking ? "Checking..." : "Re-run Cross-Modal Check"}
          </button>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5">
            <p className="text-xs text-slate-500">Internally Flagged Claims</p>
            <p
              className={`mt-1 text-xl font-semibold tabular-nums ${
                dualMatrix.internalConflictOnly > 0
                  ? "text-rose-700"
                  : "text-emerald-700"
              }`}
            >
              {dualMatrix.internalConflictOnly}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              {summary
                ? `${summary.cross_modal_pairs_checked} pair(s) · ${summary.rollup_checks_performed} roll-up(s)`
                : "Not checked yet"}
            </p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5">
            <p className="text-xs text-slate-500">Externally Contradicted</p>
            <p
              className={`mt-1 text-xl font-semibold tabular-nums ${
                dualMatrix.externalContradicted > 0
                  ? "text-rose-700"
                  : "text-slate-900"
              }`}
            >
              {dualMatrix.externalContradicted}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Conflicted with external sources
            </p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5">
            <p className="text-xs text-slate-500">Dual Verified</p>
            <p className="mt-1 text-xl font-semibold tabular-nums text-emerald-700">
              {dualMatrix.dualVerified}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Consistent &amp; externally supported
            </p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5">
            <p className="text-xs text-slate-500">Unverifiable / Pending</p>
            <p className="mt-1 text-xl font-semibold tabular-nums text-slate-700">
              {dualMatrix.needsReview + dualMatrix.unverifiedCount}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              {dualMatrix.unverifiedCount} awaiting external check
            </p>
          </div>
        </div>
      </section>

      {/* Cross-Modal Findings List */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Internal Cross-Modal Consistency Findings
            </h3>
            <p className="text-xs text-slate-500">
              Flags contradictions between narrative prose, structured tables,
              embedded charts, and Q1–Q4 fiscal roll-ups while tracking upstream
              OCR certainty.
            </p>
          </div>

          <div className="inline-flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1">
            {tabs.map((tab) => {
              const active = filter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setFilter(tab.id)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition whitespace-nowrap shrink-0 ${
                    active
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="mt-5 divide-y divide-slate-200 border-t border-slate-200">
          {filtered.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-400">
              {findings.length === 0
                ? "No comparable cross-modal metric pairs were found in this report."
                : "No findings match the selected filter."}
            </div>
          ) : (
            filtered.map((finding) => {
              const certaintyPct = Math.round(
                finding.pair_extraction_certainty * 100
              );
              const confidencePct = Math.round(finding.finding_confidence * 100);

              return (
                <article key={finding.finding_id} className="py-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-slate-500">
                      <span
                        className={`font-semibold ${
                          STATUS_COLORS[finding.status]
                        }`}
                      >
                        {STATUS_LABELS[finding.status]}
                      </span>
                      {finding.severity !== "none" && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span className="font-medium capitalize text-slate-700">
                            {finding.severity} severity
                          </span>
                        </>
                      )}
                      <span aria-hidden="true">·</span>
                      <span className="font-semibold text-slate-900">
                        {finding.metric}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span>{finding.period}</span>
                      <span aria-hidden="true">·</span>
                      <span>{CHECK_TYPE_LABELS[finding.check_type]}</span>
                      <span aria-hidden="true">·</span>
                      <span className="font-mono text-slate-400">
                        {finding.finding_id}
                      </span>
                    </div>

                    <div className="flex items-center gap-3 font-mono tabular-nums text-slate-600">
                      {finding.relative_difference_pct > 0 && (
                        <span className="font-semibold text-rose-700">
                          Δ {finding.relative_difference_pct.toFixed(2)}%
                        </span>
                      )}
                      <span>Extract {certaintyPct}%</span>
                      <span className="font-semibold text-slate-900">
                        Conf {confidencePct}%
                      </span>
                    </div>
                  </div>

                  <p className="mt-2 text-sm leading-relaxed text-slate-800">
                    {finding.explanation}
                  </p>

                  {finding.possible_ocr_artifact && (
                    <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                      Low upstream extraction certainty ({certaintyPct}%): inspect
                      the source chart image in the Charts &amp; Tables tab to rule
                      out an OCR misread before treating this as a report error.
                    </p>
                  )}

                  {finding.check_type.startsWith("quarterly_rollup") &&
                    finding.expected_value !== null &&
                    finding.observed_value !== null && (
                      <div className="mt-2.5 flex flex-wrap items-center gap-4 text-xs text-slate-600">
                        <span>
                          Q1–Q4 Sum (Expected):{" "}
                          <strong className="font-mono tabular-nums text-slate-900">
                            {finding.expected_value}
                          </strong>
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>
                          Reported FY Total:{" "}
                          <strong className="font-mono tabular-nums text-slate-900">
                            {finding.observed_value}
                          </strong>
                        </span>
                      </div>
                    )}

                  <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200">
                    <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                      <thead className="bg-slate-50 text-slate-500">
                        <tr>
                          <th className="px-3 py-2 font-medium">Modality</th>
                          <th className="px-3 py-2 font-medium">Claim / Source</th>
                          <th className="px-3 py-2 font-medium text-right">
                            Parsed Value
                          </th>
                          <th className="px-3 py-2 font-medium text-right">
                            Extraction
                          </th>
                          <th className="px-3 py-2 font-medium">Excerpt</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 bg-white">
                        {finding.claims.map((ref) => (
                          <tr key={`${finding.finding_id}_${ref.claim_id}`}>
                            <td className="whitespace-nowrap px-3 py-2">
                              <span
                                className={`font-semibold ${
                                  MODALITY_COLORS[ref.modality]
                                }`}
                              >
                                {MODALITY_LABELS[ref.modality]}
                              </span>
                            </td>
                            <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-600">
                              {ref.claim_id} · p.{ref.page_number} ·{" "}
                              {ref.source_element_id}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums text-slate-900">
                              {ref.display_value}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-slate-600">
                              {Math.round(ref.extraction_confidence * 100)}%
                            </td>
                            <td className="max-w-md truncate px-3 py-2 text-slate-600">
                              {ref.claim_text}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </article>
              );
            })
          )}
        </div>
      </section>
    </div>
  );
}

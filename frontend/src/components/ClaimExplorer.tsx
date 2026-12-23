"use client";

import { useMemo, useState } from "react";
import type {
  AtomicClaim,
  ClaimVerification,
  ConsistencyFinding,
  Modality,
  VerificationLabel,
} from "@/types/report";

interface ClaimExplorerProps {
  claims: AtomicClaim[];
  verifications: ClaimVerification[];
  consistencyFindings: ConsistencyFinding[];
  flaggedClaimIds: string[];
  verifyingClaimId: string | null;
  isBatchVerifying: boolean;
  onVerifyClaim: (claimId: string) => void;
}

type VerdictFilter =
  | "all"
  | "internal_conflict"
  | VerificationLabel
  | "unverified";

const MODALITY_LABELS: Record<Modality, string> = {
  text: "Text",
  table: "Table",
  chart: "Chart",
};

const MODALITY_TEXT_COLORS: Record<Modality, string> = {
  text: "text-blue-700",
  table: "text-emerald-700",
  chart: "text-amber-700",
};

const VERDICT_LABELS: Record<VerificationLabel, string> = {
  supported: "Supported",
  contradicted: "Contradicted",
  unverifiable: "Unverifiable",
};

const VERDICT_TEXT_COLORS: Record<VerificationLabel, string> = {
  supported: "text-emerald-700",
  contradicted: "text-rose-700",
  unverifiable: "text-amber-700",
};

const SOURCE_LABELS: Record<string, string> = {
  sec_edgar: "SEC EDGAR",
  tavily: "Tavily Web",
  wikipedia: "Wikipedia",
  duckduckgo: "DuckDuckGo",
};

const PROVIDER_LABELS: Record<string, string> = {
  gemini: "Gemini",
  openai: "OpenAI",
  deepseek: "DeepSeek",
};

function barColor(pct: number): string {
  if (pct >= 78) return "bg-emerald-600";
  if (pct >= 50) return "bg-amber-500";
  return "bg-rose-600";
}

function isSafeHttpUrl(url: string): boolean {
  return /^https?:\/\//i.test(url.trim());
}

export function ClaimExplorer({
  claims,
  verifications,
  consistencyFindings,
  flaggedClaimIds,
  verifyingClaimId,
  isBatchVerifying,
  onVerifyClaim,
}: ClaimExplorerProps) {
  const [modalityFilter, setModalityFilter] = useState<"all" | Modality>("all");
  const [verdictFilter, setVerdictFilter] = useState<VerdictFilter>("all");
  const [query, setQuery] = useState("");
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});

  const verificationMap = useMemo(() => {
    const map = new Map<string, ClaimVerification>();
    for (const v of verifications) {
      map.set(v.claim_id, v);
    }
    return map;
  }, [verifications]);

  const flaggedSet = useMemo(() => new Set(flaggedClaimIds), [flaggedClaimIds]);

  const findingsByClaim = useMemo(() => {
    const map = new Map<string, ConsistencyFinding[]>();
    for (const f of consistencyFindings) {
      for (const ref of f.claims) {
        const list = map.get(ref.claim_id) ?? [];
        list.push(f);
        map.set(ref.claim_id, list);
      }
    }
    return map;
  }, [consistencyFindings]);

  const modalityCounts = useMemo(() => {
    const map: Record<string, number> = {
      all: claims.length,
      text: 0,
      table: 0,
      chart: 0,
    };
    for (const c of claims) {
      map[c.modality] = (map[c.modality] ?? 0) + 1;
    }
    return map;
  }, [claims]);

  const verdictCounts = useMemo(() => {
    const map: Record<VerdictFilter, number> = {
      all: claims.length,
      internal_conflict: 0,
      supported: 0,
      contradicted: 0,
      unverifiable: 0,
      unverified: 0,
    };
    for (const c of claims) {
      if (flaggedSet.has(c.claim_id)) {
        map.internal_conflict += 1;
      }
      const v = verificationMap.get(c.claim_id);
      if (!v) {
        map.unverified += 1;
      } else {
        map[v.final_verdict] += 1;
      }
    }
    return map;
  }, [claims, verificationMap, flaggedSet]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return claims.filter((c) => {
      if (modalityFilter !== "all" && c.modality !== modalityFilter) return false;
      const v = verificationMap.get(c.claim_id);
      if (verdictFilter === "internal_conflict" && !flaggedSet.has(c.claim_id)) {
        return false;
      }
      if (verdictFilter === "unverified" && v) return false;
      if (
        verdictFilter !== "all" &&
        verdictFilter !== "unverified" &&
        verdictFilter !== "internal_conflict" &&
        v?.final_verdict !== verdictFilter
      ) {
        return false;
      }
      if (!q) return true;
      return (
        c.claim_text.toLowerCase().includes(q) ||
        (c.metric ?? "").toLowerCase().includes(q) ||
        (c.entity ?? "").toLowerCase().includes(q) ||
        (c.period ?? "").toLowerCase().includes(q) ||
        (c.value ?? "").toLowerCase().includes(q) ||
        (v?.confidence.explanation ?? "").toLowerCase().includes(q)
      );
    });
  }, [claims, modalityFilter, verdictFilter, query, verificationMap, flaggedSet]);

  const toggleExpand = (claimId: string) => {
    setExpandedIds((prev) => ({ ...prev, [claimId]: !prev[claimId] }));
  };

  const modalityTabs: Array<{ id: "all" | Modality; label: string }> = [
    { id: "all", label: `All (${modalityCounts.all})` },
    { id: "text", label: `Text (${modalityCounts.text})` },
    { id: "table", label: `Table (${modalityCounts.table})` },
    { id: "chart", label: `Chart (${modalityCounts.chart})` },
  ];

  const verdictTabs: Array<{ id: VerdictFilter; label: string }> = [
    { id: "all", label: `All (${verdictCounts.all})` },
    {
      id: "internal_conflict",
      label: `Internal Conflicts (${verdictCounts.internal_conflict})`,
    },
    { id: "supported", label: `Supported (${verdictCounts.supported})` },
    { id: "contradicted", label: `Contradicted (${verdictCounts.contradicted})` },
    { id: "unverifiable", label: `Unverifiable (${verdictCounts.unverifiable})` },
    { id: "unverified", label: `Pending (${verdictCounts.unverified})` },
  ];

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Atomic Claims &amp; Dual-Audit Trail
          </h3>
          <p className="text-xs text-slate-500">
            Every claim pairs internal cross-modal consistency flags with
            external 3-LLM verification and calibrated confidence.
          </p>
        </div>

        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search claims, metrics, periods..."
          className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:bg-white focus:outline-none sm:w-64"
        />
      </div>

      <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div className="inline-flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1">
          {modalityTabs.map((tab) => {
            const active = modalityFilter === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setModalityFilter(tab.id)}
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

        <div className="inline-flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1">
          {verdictTabs.map((tab) => {
            const active = verdictFilter === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setVerdictFilter(tab.id)}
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
          <p className="py-10 text-center text-sm text-slate-400">
            No claims match the current filter.
          </p>
        ) : (
          filtered.map((claim) => {
            const verification = verificationMap.get(claim.claim_id);
            const claimFindings = findingsByClaim.get(claim.claim_id) ?? [];
            const hasInternalConflict = flaggedSet.has(claim.claim_id);
            const certaintyPct = Math.round(claim.extraction_confidence * 100);
            const calibratedPct = verification
              ? Math.round(verification.confidence.calibrated_confidence * 100)
              : null;
            const isExpanded = Boolean(expandedIds[claim.claim_id]);
            const isThisVerifying = verifyingClaimId === claim.claim_id;
            const hasAuditDetail =
              Boolean(verification) || claimFindings.length > 0;

            const structuredFields = [
              claim.entity ? `Entity: ${claim.entity}` : null,
              claim.metric ? `Metric: ${claim.metric}` : null,
              claim.value ? `Value: ${claim.value}` : null,
              claim.unit ? `Unit: ${claim.unit}` : null,
              claim.period ? `Period: ${claim.period}` : null,
            ].filter(Boolean) as string[];

            return (
              <article key={claim.claim_id} className="py-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                    <span
                      className={`font-semibold ${
                        MODALITY_TEXT_COLORS[claim.modality]
                      }`}
                    >
                      {MODALITY_LABELS[claim.modality]}
                    </span>
                    <span aria-hidden="true">·</span>
                    <span className="font-mono text-slate-600">
                      {claim.claim_id}
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>Page {claim.page_number}</span>
                    <span aria-hidden="true">·</span>
                    <span className="font-mono text-slate-400">
                      {claim.source_element_id}
                    </span>
                    {hasInternalConflict && (
                      <>
                        <span aria-hidden="true">·</span>
                        <span className="font-semibold text-rose-700">
                          Internal Conflict
                        </span>
                      </>
                    )}
                    <span aria-hidden="true">·</span>
                    {verification ? (
                      <span
                        className={`font-semibold ${
                          VERDICT_TEXT_COLORS[verification.final_verdict]
                        }`}
                      >
                        External: {VERDICT_LABELS[verification.final_verdict]}
                      </span>
                    ) : (
                      <span className="text-slate-400">External: Pending</span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-4">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-slate-500">OCR/Extract</span>
                      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200">
                        <div
                          className={`h-full rounded-full ${barColor(
                            certaintyPct
                          )}`}
                          style={{ width: `${certaintyPct}%` }}
                        />
                      </div>
                      <span className="w-8 text-right font-mono font-medium tabular-nums text-slate-700">
                        {certaintyPct}%
                      </span>
                    </div>

                    {calibratedPct !== null && (
                      <div className="flex items-center gap-2 text-xs">
                        <span className="text-slate-500">Calibrated</span>
                        <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200">
                          <div
                            className={`h-full rounded-full ${barColor(
                              calibratedPct
                            )}`}
                            style={{ width: `${calibratedPct}%` }}
                          />
                        </div>
                        <span className="w-8 text-right font-mono font-semibold tabular-nums text-slate-900">
                          {calibratedPct}%
                        </span>
                      </div>
                    )}

                    <button
                      type="button"
                      disabled={isBatchVerifying || isThisVerifying}
                      onClick={() => onVerifyClaim(claim.claim_id)}
                      className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 whitespace-nowrap shrink-0"
                    >
                      {isThisVerifying
                        ? "Verifying..."
                        : verification
                        ? "Re-verify"
                        : "Verify"}
                    </button>
                  </div>
                </div>

                <p className="mt-2 text-sm leading-relaxed text-slate-900">
                  {claim.claim_text}
                </p>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    {structuredFields.map((field, idx) => (
                      <span key={field}>
                        {idx > 0 && (
                          <span aria-hidden="true" className="mr-2 text-slate-300">
                            ·
                          </span>
                        )}
                        {field}
                      </span>
                    ))}
                  </div>

                  {hasAuditDetail && (
                    <button
                      type="button"
                      onClick={() => toggleExpand(claim.claim_id)}
                      className="font-medium text-slate-700 underline-offset-2 hover:text-slate-900 hover:underline whitespace-nowrap shrink-0"
                    >
                      {isExpanded
                        ? "Hide audit trail"
                        : `Inspect audit trail (${
                            claimFindings.length
                          } internal · ${
                            verification ? verification.evidence.length : 0
                          } external)`}
                    </button>
                  )}
                </div>

                {hasAuditDetail && isExpanded && (
                  <div className="mt-4 space-y-4 rounded-lg bg-slate-50 p-4 text-xs">
                    {/* Internal Cross-Modal Findings for this claim */}
                    {claimFindings.length > 0 && (
                      <div className="space-y-2 border-b border-slate-200 pb-3">
                        <p className="font-semibold text-slate-900">
                          Internal Cross-Modal Checks ({claimFindings.length})
                        </p>
                        <ul className="space-y-1.5">
                          {claimFindings.map((f) => (
                            <li
                              key={f.finding_id}
                              className="rounded-lg border border-slate-200 bg-white px-3 py-2"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span
                                  className={`font-semibold ${
                                    f.status === "contradiction"
                                      ? "text-rose-700"
                                      : f.status === "warning"
                                      ? "text-amber-700"
                                      : "text-emerald-700"
                                  }`}
                                >
                                  {f.status === "contradiction"
                                    ? "Contradiction"
                                    : f.status === "warning"
                                    ? "Variance Warning"
                                    : "Consistent"}{" "}
                                  · {f.metric} ({f.period})
                                </span>
                                <span className="font-mono tabular-nums text-slate-500">
                                  {f.relative_difference_pct > 0
                                    ? `Δ ${f.relative_difference_pct.toFixed(2)}% · `
                                    : ""}
                                  Conf {Math.round(f.finding_confidence * 100)}%
                                </span>
                              </div>
                              <p className="mt-1 text-slate-600">
                                {f.explanation}
                              </p>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Phase 2 Confidence & 3-LLM Panel */}
                    {verification && (
                      <>
                        <div className="space-y-2 border-b border-slate-200 pb-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">
                              Confidence Calibration (
                              {verification.confidence.reliability_tier}{" "}
                              reliability)
                            </span>
                            <span className="font-mono text-slate-500">
                              Mode:{" "}
                              {verification.verification_mode.replace(/_/g, " ")}
                            </span>
                          </div>
                          <p className="text-slate-600">
                            {verification.confidence.explanation}
                          </p>
                          <div className="grid grid-cols-2 gap-3 pt-1 sm:grid-cols-5">
                            <div>
                              <span className="text-slate-400">Extraction</span>
                              <p className="font-mono font-semibold tabular-nums text-slate-800">
                                {Math.round(
                                  verification.confidence.extraction_certainty *
                                    100
                                )}
                                %
                              </p>
                            </div>
                            <div>
                              <span className="text-slate-400">
                                Evidence Quality
                              </span>
                              <p className="font-mono font-semibold tabular-nums text-slate-800">
                                {Math.round(
                                  verification.confidence.evidence_quality * 100
                                )}
                                %
                              </p>
                            </div>
                            <div>
                              <span className="text-slate-400">
                                Panel Agreement
                              </span>
                              <p className="font-mono font-semibold tabular-nums text-slate-800">
                                {Math.round(
                                  verification.confidence.panel_agreement * 100
                                )}
                                %
                              </p>
                            </div>
                            <div>
                              <span className="text-slate-400">Penalty</span>
                              <p className="font-mono font-semibold tabular-nums text-rose-700">
                                -
                                {Math.round(
                                  verification.confidence.uncertainty_penalty *
                                    100
                                )}
                                %
                              </p>
                            </div>
                            <div>
                              <span className="text-slate-400">
                                Calibrated Final
                              </span>
                              <p className="font-mono font-semibold tabular-nums text-slate-900">
                                {Math.round(
                                  verification.confidence.calibrated_confidence *
                                    100
                                )}
                                %
                              </p>
                            </div>
                          </div>
                        </div>

                        <div className="space-y-2 border-b border-slate-200 pb-3">
                          <p className="font-semibold text-slate-900">
                            3-LLM Verifier Panel
                          </p>
                          <div className="grid gap-3 md:grid-cols-3">
                            {verification.verifier_votes.map((vote) => (
                              <div
                                key={vote.provider}
                                className="rounded-lg border border-slate-200 bg-white p-3"
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-semibold text-slate-900">
                                    {PROVIDER_LABELS[vote.provider] ??
                                      vote.provider}
                                  </span>
                                  <span className="font-mono text-[11px] text-slate-400 truncate">
                                    {vote.model}
                                  </span>
                                </div>

                                {vote.status === "completed" && vote.verdict ? (
                                  <>
                                    <div className="mt-1.5 flex items-center gap-2 text-xs">
                                      <span
                                        className={`font-semibold ${
                                          VERDICT_TEXT_COLORS[vote.verdict]
                                        }`}
                                      >
                                        {VERDICT_LABELS[vote.verdict]}
                                      </span>
                                      <span
                                        aria-hidden="true"
                                        className="text-slate-300"
                                      >
                                        ·
                                      </span>
                                      <span className="font-mono tabular-nums text-slate-700">
                                        {Math.round(
                                          (vote.confidence ?? 0) * 100
                                        )}
                                        %
                                      </span>
                                      {vote.latency_ms !== null && (
                                        <>
                                          <span
                                            aria-hidden="true"
                                            className="text-slate-300"
                                          >
                                            ·
                                          </span>
                                          <span className="font-mono tabular-nums text-slate-400">
                                            {vote.latency_ms}ms
                                          </span>
                                        </>
                                      )}
                                    </div>
                                    {vote.rationale && (
                                      <p className="mt-1.5 leading-relaxed text-slate-600">
                                        {vote.rationale}
                                      </p>
                                    )}
                                    {vote.cited_evidence_ids.length > 0 && (
                                      <p className="mt-1 font-mono text-[11px] text-slate-400">
                                        Cited:{" "}
                                        {vote.cited_evidence_ids.join(", ")}
                                      </p>
                                    )}
                                  </>
                                ) : (
                                  <p className="mt-1.5 text-slate-500">
                                    {vote.status === "unconfigured"
                                      ? "Seat not configured"
                                      : "Verification error"}
                                    {vote.error_message
                                      ? ` — ${vote.error_message}`
                                      : ""}
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>

                        <div className="space-y-2">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <p className="font-semibold text-slate-900">
                              Retrieved External Evidence (
                              {verification.evidence.length})
                            </p>
                            <span className="font-mono text-[11px] text-slate-500 truncate max-w-md">
                              Query: {verification.retrieval_query}
                            </span>
                          </div>

                          {verification.evidence.length === 0 ? (
                            <p className="text-slate-500">
                              No external evidence snippets were retrieved for
                              this claim.
                            </p>
                          ) : (
                            <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
                              {verification.evidence.map((ev) => (
                                <li key={ev.evidence_id} className="p-3">
                                  <div className="flex flex-wrap items-center justify-between gap-2">
                                    <div className="flex flex-wrap items-center gap-2 min-w-0">
                                      <span className="font-mono text-[11px] text-slate-400">
                                        {ev.evidence_id}
                                      </span>
                                      {isSafeHttpUrl(ev.url) ? (
                                        <a
                                          href={ev.url}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="font-medium text-slate-900 underline-offset-2 hover:underline truncate max-w-md"
                                        >
                                          {ev.title}
                                        </a>
                                      ) : (
                                        <span className="font-medium text-slate-900 truncate max-w-md">
                                          {ev.title}
                                        </span>
                                      )}
                                    </div>
                                    <div className="flex items-center gap-2 text-[11px] text-slate-500 shrink-0">
                                      <span>
                                        {SOURCE_LABELS[ev.source_type] ??
                                          ev.source_type}
                                      </span>
                                      <span aria-hidden="true">·</span>
                                      <span>{ev.domain}</span>
                                      <span aria-hidden="true">·</span>
                                      <span className="font-mono tabular-nums">
                                        Rel{" "}
                                        {Math.round(ev.relevance_score * 100)}%
                                      </span>
                                      <span aria-hidden="true">·</span>
                                      <span className="font-mono tabular-nums">
                                        Auth{" "}
                                        {Math.round(ev.authority_score * 100)}%
                                      </span>
                                      {ev.numeric_match !== "none" && (
                                        <>
                                          <span aria-hidden="true">·</span>
                                          <span
                                            className={
                                              ev.numeric_match === "mismatch"
                                                ? "font-semibold text-rose-700"
                                                : "font-semibold text-emerald-700"
                                            }
                                          >
                                            Num: {ev.numeric_match}
                                          </span>
                                        </>
                                      )}
                                    </div>
                                  </div>
                                  {ev.snippet && (
                                    <p className="mt-1 leading-relaxed text-slate-600">
                                      {ev.snippet}
                                    </p>
                                  )}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      </>
                    )}
                  </div>
                )}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}

"use client";

import type { HealthResponse } from "@/types/report";

interface HeaderStatusProps {
  health: HealthResponse | null;
  healthError: string | null;
}

export function HeaderStatus({ health, healthError }: HeaderStatusProps) {
  const isOnline = health?.status === "ok";
  const caps = health?.capabilities;
  const activeProviders = caps?.active_verifier_providers ?? [];
  const activeCount = caps?.active_verifier_count ?? activeProviders.length;

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-8 px-6 py-3.5">
        <div className="flex items-center gap-3 shrink-0">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-xs font-bold tracking-tight text-white">
            TL
          </div>
          <span className="text-base font-semibold tracking-tight text-slate-900 whitespace-nowrap">
            TruthLens
          </span>
        </div>

        <div className="hidden md:flex items-center gap-2 text-xs text-slate-500 min-w-0 truncate">
          <span className="font-medium text-slate-700 whitespace-nowrap">
            Phase {health?.phase ?? 2} · Verification &amp; Confidence Engine
          </span>
          <span aria-hidden="true">·</span>
          <span className="whitespace-nowrap">
            Panel:{" "}
            <strong className="font-medium tabular-nums text-slate-800">
              {activeCount}/3 LLMs
            </strong>
            {activeProviders.length > 0
              ? ` (${activeProviders.join(", ")})`
              : " (evidence-only fallback)"}
          </span>
          <span aria-hidden="true">·</span>
          <span className="whitespace-nowrap">
            Retrieval: {(caps?.retrieval_sources ?? ["sec_edgar", "wikipedia"]).length} sources
          </span>
        </div>

        <div className="flex items-center gap-3 text-xs shrink-0">
          {isOnline ? (
            <span className="inline-flex items-center gap-1.5 font-medium text-emerald-700 whitespace-nowrap">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              API Connected
            </span>
          ) : (
            <span
              className="inline-flex items-center gap-1.5 font-medium text-rose-700 whitespace-nowrap"
              title={healthError || "Backend API unreachable"}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
              API Offline
            </span>
          )}
        </div>
      </div>
    </header>
  );
}

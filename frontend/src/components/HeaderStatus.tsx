"use client";

import type { HealthResponse } from "@/types/report";

export type WorkspaceView = "auditor" | "benchmark";

interface HeaderStatusProps {
  health: HealthResponse | null;
  healthError: string | null;
  activeView: WorkspaceView;
  onChangeView: (view: WorkspaceView) => void;
}

export function HeaderStatus({
  health,
  healthError,
  activeView,
  onChangeView,
}: HeaderStatusProps) {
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

        <nav className="flex items-center gap-6 text-sm font-medium">
          <button
            type="button"
            onClick={() => onChangeView("auditor")}
            className={`border-b-2 py-1 transition whitespace-nowrap shrink-0 ${
              activeView === "auditor"
                ? "border-slate-900 text-slate-900"
                : "border-transparent text-slate-500 hover:text-slate-900"
            }`}
          >
            Report Auditor
          </button>
          <button
            type="button"
            onClick={() => onChangeView("benchmark")}
            className={`border-b-2 py-1 transition whitespace-nowrap shrink-0 ${
              activeView === "benchmark"
                ? "border-slate-900 text-slate-900"
                : "border-transparent text-slate-500 hover:text-slate-900"
            }`}
          >
            Evaluation Benchmark
          </button>
        </nav>

        <div className="flex items-center gap-3 text-xs shrink-0">
          <span className="hidden lg:inline text-slate-500 whitespace-nowrap">
            Panel:{" "}
            <strong className="font-medium tabular-nums text-slate-800">
              {activeCount}/3 LLMs
            </strong>
          </span>
          <span aria-hidden="true" className="hidden lg:inline text-slate-300">
            ·
          </span>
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

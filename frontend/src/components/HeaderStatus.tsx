"use client";

import type { HealthResponse } from "@/types/report";

interface HeaderStatusProps {
  health: HealthResponse | null;
  healthError: string | null;
}

export function HeaderStatus({ health, healthError }: HeaderStatusProps) {
  const isOnline = health?.status === "ok";
  const caps = health?.capabilities;

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-sm font-bold tracking-tight text-white shadow-sm">
            TL
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-semibold tracking-tight text-slate-900">
                TruthLens
              </h1>
              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 ring-1 ring-inset ring-indigo-200">
                Phase 1 · Multimodal Ingestion
              </span>
            </div>
            <p className="text-xs text-slate-500">
              AI-Generated Finance Report Auditability System
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {isOnline ? (
            <>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700 ring-1 ring-inset ring-emerald-200">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                API Online
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-700">
                OCR: {caps?.ocr_engine ?? "rapidocr"}
              </span>
              <span
                className={`rounded-full px-2.5 py-1 font-medium ring-1 ring-inset ${
                  caps?.gemini_configured
                    ? "bg-blue-50 text-blue-700 ring-blue-200"
                    : "bg-amber-50 text-amber-800 ring-amber-200"
                }`}
              >
                {caps?.gemini_configured
                  ? `Gemini: ${caps.gemini_model}`
                  : "Gemini: Fallback Mode (no key)"}
              </span>
            </>
          ) : (
            <span
              className="inline-flex items-center gap-1.5 rounded-full bg-rose-50 px-2.5 py-1 font-medium text-rose-700 ring-1 ring-inset ring-rose-200"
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

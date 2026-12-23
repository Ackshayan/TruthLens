"use client";

import type { BenchmarkRunResult } from "@/types/report";

interface BenchmarkDashboardProps {
  result: BenchmarkRunResult | null;
  isRunning: boolean;
  error: string | null;
  onRunBenchmark: () => void;
  onExportBenchmarkJson: () => void;
}

const CATEGORY_LABELS: Record<string, string> = {
  cross_modal_conflict: "Cross-Modal Conflict",
  quarterly_rollup: "Quarterly Roll-Up",
  true_negative_control: "True Negative Control",
  ocr_uncertainty: "OCR Uncertainty",
  percentage_conflict: "Margin / % Conflict",
  scale_normalization: "Scale Normalization",
};

export function BenchmarkDashboard({
  result,
  isRunning,
  error,
  onRunBenchmark,
  onExportBenchmarkJson,
}: BenchmarkDashboardProps) {
  const m = result?.metrics;

  const kpis = m
    ? [
        {
          label: "Overall Pass Rate",
          value: `${m.cases_passed}/${m.total_cases}`,
          sub: `${(m.case_pass_rate * 100).toFixed(1)}% suite accuracy`,
          accent:
            m.case_pass_rate >= 0.95 ? "text-emerald-700" : "text-amber-700",
        },
        {
          label: "Conflict F1-Score",
          value: `${(m.conflict_f1 * 100).toFixed(1)}%`,
          sub: `P ${(m.conflict_precision * 100).toFixed(0)}% · R ${(
            m.conflict_recall * 100
          ).toFixed(0)}% · FPR ${(m.false_positive_rate * 100).toFixed(0)}%`,
          accent: m.conflict_f1 >= 0.9 ? "text-emerald-700" : "text-amber-700",
        },
        {
          label: "Verdict & Roll-Up Acc",
          value: `${(m.calibration_verdict_accuracy * 100).toFixed(1)}%`,
          sub: `Roll-Up Accuracy ${(m.rollup_accuracy * 100).toFixed(0)}%`,
          accent: "text-slate-900",
        },
        {
          label: "Calibration (Brier / ECE)",
          value: `${m.calibration_brier_score.toFixed(3)}`,
          sub: `ECE ${m.calibration_ece.toFixed(3)} (lower is better)`,
          accent:
            m.calibration_brier_score <= 0.12
              ? "text-emerald-700"
              : "text-amber-700",
        },
        {
          label: "Low-OCR Dampening",
          value: `-${(m.ocr_confidence_dampening * 100).toFixed(1)} pts`,
          sub: `OCR Artifact Recall ${(m.ocr_artifact_recall * 100).toFixed(
            0
          )}%`,
          accent: "text-slate-900",
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-slate-900">
            {result?.name ?? "TruthLens Finance Multimodal Audit Benchmark"}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            {result?.description ??
              "Evaluates cross-modal contradiction detection, quarterly roll-up arithmetic, unit-scale normalization, OCR artifact flagging, and confidence calibration."}
          </p>
          {result && (
            <p className="mt-1.5 text-xs text-slate-400">
              Version {result.benchmark_version} · Last executed{" "}
              {new Date(result.executed_at).toLocaleString()}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {result && (
            <button
              type="button"
              onClick={onExportBenchmarkJson}
              className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50 whitespace-nowrap shrink-0"
            >
              Export Benchmark JSON
            </button>
          )}
          <button
            type="button"
            disabled={isRunning}
            onClick={onRunBenchmark}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0"
          >
            {isRunning ? "Running Benchmark..." : "Run Evaluation Benchmark"}
          </button>
        </div>
      </section>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {!result ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
          <p className="text-sm font-medium text-slate-800">
            Ready to run the Finance Evaluation Benchmark
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Executes 6 multimodal finance audit cases and 6 confidence
            calibration scenarios against the live backend engine.
          </p>
          <button
            type="button"
            disabled={isRunning}
            onClick={onRunBenchmark}
            className="mt-4 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-slate-800 disabled:opacity-60"
          >
            {isRunning ? "Running..." : "Run Evaluation Benchmark"}
          </button>
        </div>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {kpis.map((kpi) => (
              <div
                key={kpi.label}
                className="rounded-xl border border-slate-200 bg-white p-4"
              >
                <p className="text-xs font-medium text-slate-500">
                  {kpi.label}
                </p>
                <p
                  className={`mt-1 text-2xl font-semibold tracking-tight tabular-nums ${kpi.accent}`}
                >
                  {kpi.value}
                </p>
                <p className="mt-0.5 text-xs text-slate-400">{kpi.sub}</p>
              </div>
            ))}
          </div>

          {/* Cross-Modal Suite Table */}
          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Cross-Modal &amp; Roll-Up Audit Suite (
                {result.cross_modal_results.length} cases)
              </h3>
              <p className="text-xs text-slate-500">
                Measures contradiction recall, false-positive control, scale
                normalization ($B vs. $M), and low-OCR artifact detection.
              </p>
            </div>

            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Benchmark Case</th>
                    <th className="px-4 py-2.5 font-medium">Category</th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Conflicts (Det/Exp)
                    </th>
                    <th className="px-4 py-2.5 font-medium">Roll-Up</th>
                    <th className="px-4 py-2.5 font-medium">OCR Flag</th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Consistency
                    </th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Latency
                    </th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {result.cross_modal_results.map((row) => (
                    <tr key={row.case_id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <p className="font-medium text-slate-900">{row.title}</p>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {row.description}
                        </p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                        {CATEGORY_LABELS[row.category] ?? row.category}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums text-slate-800">
                        {row.detected_contradictions} /{" "}
                        {row.expected_contradictions}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                        {row.detected_rollup_conflict ? "Conflict" : "Aligned"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                        {row.detected_ocr_artifact ? "Flagged" : "Clean"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums text-slate-800">
                        {Math.round(row.consistency_score * 100)}%
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums text-slate-500">
                        {row.latency_ms.toFixed(2)}ms
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-semibold">
                        <span
                          className={
                            row.passed ? "text-emerald-700" : "text-rose-700"
                          }
                        >
                          {row.passed ? "Pass" : "Fail"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Calibration Scenarios Table */}
          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Confidence Calibration &amp; Uncertainty Propagation (
                {result.calibration_results.length} scenarios)
              </h3>
              <p className="text-xs text-slate-500">
                Validates 3-LLM panel consensus weighting, conservative deadlock
                resolution, evidence-only capping, and OCR uncertainty
                propagation.
              </p>
            </div>

            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Scenario</th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      OCR / Extract
                    </th>
                    <th className="px-4 py-2.5 font-medium">
                      Verdict (Pred / Exp)
                    </th>
                    <th className="px-4 py-2.5 font-medium">Tier</th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Calibrated Conf
                    </th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Agreement
                    </th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Brier Error
                    </th>
                    <th className="px-4 py-2.5 font-medium text-right">
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {result.calibration_results.map((scen) => (
                    <tr key={scen.scenario_id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {scen.title}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums text-slate-700">
                        {Math.round(scen.extraction_confidence * 100)}%
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 capitalize text-slate-700">
                        {scen.predicted_verdict} / {scen.expected_verdict}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 capitalize text-slate-600">
                        {scen.predicted_tier}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono font-semibold tabular-nums text-slate-900">
                        {Math.round(scen.calibrated_confidence * 100)}%
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums text-slate-600">
                        {Math.round(scen.panel_agreement * 100)}%
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums text-slate-600">
                        {scen.brier_error.toFixed(4)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-semibold">
                        <span
                          className={
                            scen.passed ? "text-emerald-700" : "text-rose-700"
                          }
                        >
                          {scen.passed ? "Pass" : "Fail"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

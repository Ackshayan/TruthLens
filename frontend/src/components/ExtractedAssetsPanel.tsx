"use client";

import { API_BASE_URL } from "@/lib/api";
import type { ExtractedTable, ExtractedVisual } from "@/types/report";

interface ExtractedAssetsPanelProps {
  visuals: ExtractedVisual[];
  tables: ExtractedTable[];
}

export function ExtractedAssetsPanel({
  visuals,
  tables,
}: ExtractedAssetsPanelProps) {
  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">
          Extracted Charts & Visuals ({visuals.length})
        </h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Isolated embedded images analyzed with RapidOCR and Gemini Vision
          (when configured).
        </p>

        {visuals.length === 0 ? (
          <p className="mt-4 rounded-xl border border-dashed border-slate-200 py-8 text-center text-sm text-slate-400">
            No embedded charts or large visuals detected in this PDF.
          </p>
        ) : (
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {visuals.map((vis) => (
              <div
                key={vis.element_id}
                className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50"
              >
                <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-2.5 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-700">
                      {vis.element_id}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-600">
                      Page {vis.page_number}
                    </span>
                    <span className="rounded bg-amber-50 px-1.5 py-0.5 font-medium text-amber-800">
                      {vis.visual_type}
                    </span>
                  </div>
                  <span className="font-semibold text-slate-700">
                    {Math.round(vis.extraction_confidence * 100)}% certainty
                  </span>
                </div>

                <div className="bg-white p-3">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`${API_BASE_URL}${vis.image_url}`}
                    alt={vis.chart_title || vis.element_id}
                    className="max-h-72 w-full rounded-lg border border-slate-100 object-contain"
                  />
                </div>

                <div className="space-y-2 border-t border-slate-200 p-4 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold text-slate-800">
                      {vis.chart_title || "Untitled Visual"}
                    </p>
                    <span className="font-mono text-[11px] text-slate-500">
                      {vis.extraction_method} · OCR{" "}
                      {Math.round(vis.ocr_confidence * 100)}%
                    </span>
                  </div>

                  {vis.data_points.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {vis.data_points.map((dp, idx) => (
                        <span
                          key={idx}
                          className="rounded-md bg-white px-2 py-0.5 text-slate-700 ring-1 ring-slate-200"
                        >
                          {dp.label}:{" "}
                          <strong>
                            {dp.value}
                            {dp.unit ? ` ${dp.unit}` : ""}
                          </strong>
                        </span>
                      ))}
                    </div>
                  )}

                  {vis.summary && (
                    <p className="text-slate-600">{vis.summary}</p>
                  )}

                  {vis.ocr_text && (
                    <details className="rounded-lg border border-slate-200 bg-white px-3 py-2">
                      <summary className="cursor-pointer font-medium text-slate-600">
                        Raw OCR Text
                      </summary>
                      <pre className="mt-2 whitespace-pre-wrap font-mono text-[11px] text-slate-500">
                        {vis.ocr_text}
                      </pre>
                    </details>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">
          Extracted Tables ({tables.length})
        </h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Structured table grids extracted via pdfplumber with bounding-box
          provenance.
        </p>

        {tables.length === 0 ? (
          <p className="mt-4 rounded-xl border border-dashed border-slate-200 py-8 text-center text-sm text-slate-400">
            No structured tables detected in this PDF.
          </p>
        ) : (
          <div className="mt-4 space-y-4">
            {tables.map((tbl) => (
              <div
                key={tbl.element_id}
                className="overflow-hidden rounded-xl border border-slate-200"
              >
                <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-2 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-700">
                      {tbl.element_id}
                    </span>
                    <span className="rounded bg-white px-1.5 py-0.5 text-slate-600 ring-1 ring-slate-200">
                      Page {tbl.page_number}
                    </span>
                  </div>
                  <span className="font-semibold text-slate-700">
                    {Math.round(tbl.extraction_confidence * 100)}% certainty
                  </span>
                </div>

                <div className="overflow-x-auto bg-white">
                  <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        {tbl.headers.map((header, i) => (
                          <th
                            key={i}
                            className="px-4 py-2.5 font-semibold text-slate-700"
                          >
                            {header}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {tbl.rows.map((row, rIdx) => (
                        <tr key={rIdx} className="hover:bg-slate-50/70">
                          {row.map((cell, cIdx) => (
                            <td
                              key={cIdx}
                              className="whitespace-nowrap px-4 py-2 text-slate-700"
                            >
                              {cell}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

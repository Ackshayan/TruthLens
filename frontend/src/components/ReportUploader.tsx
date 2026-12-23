"use client";

import { useRef, useState } from "react";

interface ReportUploaderProps {
  isLoading: boolean;
  onUploadFile: (file: File) => void;
  onRunSample: () => void;
}

export function ReportUploader({
  isLoading,
  onUploadFile,
  onRunSample,
}: ReportUploaderProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    if (!file.name.toLowerCase().endsWith(".pdf")) return;
    onUploadFile(file);
  };

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Ingest a Finance PDF Report
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Extracts text blocks, structured tables, and embedded charts with
            OCR/Vision certainty scoring and unified atomic claims.
          </p>
        </div>

        <button
          type="button"
          disabled={isLoading}
          onClick={onRunSample}
          className="inline-flex shrink-0 items-center justify-center rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isLoading ? "Processing PDF..." : "Try Sample Finance PDF"}
        </button>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          if (!isLoading) handleFiles(e.dataTransfer.files);
        }}
        onClick={() => !isLoading && inputRef.current?.click()}
        className={`mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition ${
          isDragging
            ? "border-indigo-500 bg-indigo-50/50"
            : "border-slate-300 bg-slate-50/60 hover:border-slate-400 hover:bg-slate-50"
        } ${isLoading ? "pointer-events-none opacity-60" : ""}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
        <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-white text-slate-600 shadow-sm ring-1 ring-slate-200">
          <svg
            className="h-5 w-5"
            fill="none"
            viewBox="0 0 24 24"
            strokeWidth={1.7}
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M12 16.5V9.75m0 0l3 3m-3-3l-3 3M6.75 19.5a4.5 4.5 0 01-1.41-8.775 5.25 5.25 0 0110.233-2.33 3 3 0 013.758 3.848A3.752 3.752 0 0118 19.5H6.75z"
            />
          </svg>
        </div>
        <p className="text-sm font-medium text-slate-800">
          Drop a PDF report here, or{" "}
          <span className="text-indigo-600 underline underline-offset-2">
            browse files
          </span>
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Supports digital and chart-heavy PDFs (text, tables, embedded visuals)
        </p>
      </div>
    </section>
  );
}

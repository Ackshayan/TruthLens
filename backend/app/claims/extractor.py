import json
import logging
import re
from pydantic import BaseModel, Field

from app.config import get_settings
from app.models.schemas import (
    AtomicClaim,
    ExtractedTable,
    ExtractedTextBlock,
    ExtractedVisual,
    Modality,
)

logger = logging.getLogger(__name__)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_FACTUAL_INDICATOR_RE = re.compile(
    r"(\$|€|£|\d+(?:\.\d+)?%|\b\d{1,3}(?:,\d{3})*(?:\.\d+)?\b|\bFY\s?20\d{2}\b|\bQ[1-4]\s+20\d{2}\b|"
    r"\b(?:revenue|margin|growth|profit|income|ebitda|eps|assets|liabilities|cash|debt|reported|reached|totaled|"
    r"grew|increased|decreased|declined|expanded|rose|fell|surged)\b)",
    re.IGNORECASE,
)
_VALUE_UNIT_RE = re.compile(
    r"(?P<val>[\$€£]?\s*\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>%|million|billion|thousand|M|B|K|bps)?",
    re.IGNORECASE,
)
_PERIOD_RE = re.compile(r"\b(?:FY\s?20\d{2}|Q[1-4]\s*20\d{2}|Q[1-4]|20\d{2})\b", re.IGNORECASE)
_ENTITY_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&.\-]+(?:\s+[A-Z][A-Za-z0-9&.\-]+){0,2}\s+(?:Corp|Inc|Ltd|LLC|PLC|Group|Holdings|Technologies|Bank))\b"
)


class _GeminiClaimItem(BaseModel):
    claim_text: str
    modality: Modality
    source_element_id: str
    entity: str | None = None
    metric: str | None = None
    value: str | None = None
    unit: str | None = None
    period: str | None = None
    extractor_confidence: float = Field(default=0.90, ge=0.0, le=1.0)


class _GeminiClaimBatch(BaseModel):
    claims: list[_GeminiClaimItem] = Field(default_factory=list)


def _clamp(value: float, low: float = 0.05, high: float = 0.99) -> float:
    return round(max(low, min(high, value)), 3)


def _extract_value_unit(text: str) -> tuple[str | None, str | None]:
    # Prefer currency or percentage matches first
    priority = re.search(
        r"([\$€£]\d+(?:,\d{3})*(?:\.\d+)?)\s*(million|billion|thousand|M|B|K)?|(\d+(?:\.\d+)?)\s*(%)",
        text,
        re.IGNORECASE,
    )
    if priority:
        if priority.group(1):
            return priority.group(1).replace(" ", ""), priority.group(2) or "USD"
        return f"{priority.group(3)}%", "%"

    m = _VALUE_UNIT_RE.search(text)
    if m:
        return m.group("val").replace(" ", ""), m.group("unit")
    return None, None


def _extract_period(text: str) -> str | None:
    m = _PERIOD_RE.search(text)
    return m.group(0).strip() if m else None


def _extract_entity(text: str) -> str | None:
    m = _ENTITY_RE.search(text)
    return m.group(1).strip() if m else None


def _infer_metric(text: str) -> str | None:
    lower = text.lower()
    for candidate in (
        "operating margin",
        "gross margin",
        "net margin",
        "net income",
        "free cash flow",
        "yoy growth",
        "year-over-year growth",
        "revenue",
        "ebitda",
        "eps",
        "profit",
        "debt",
        "cash",
    ):
        if candidate in lower:
            return candidate.title()
    return None


def _extract_with_gemini(
    report_id: str,
    text_blocks: list[ExtractedTextBlock],
    tables: list[ExtractedTable],
    visuals: list[ExtractedVisual],
) -> list[AtomicClaim]:
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)

    element_lookup: dict[str, tuple[int, object, float, Modality]] = {}
    context_sections: list[str] = []

    if text_blocks:
        lines = []
        for tb in text_blocks:
            element_lookup[tb.element_id] = (tb.page_number, tb.bbox, tb.extraction_confidence, "text")
            lines.append(f"[{tb.element_id} | page {tb.page_number}] {tb.text}")
        context_sections.append("TEXT BLOCKS:\n" + "\n".join(lines))

    if tables:
        lines = []
        for tbl in tables:
            element_lookup[tbl.element_id] = (tbl.page_number, tbl.bbox, tbl.extraction_confidence, "table")
            lines.append(f"[{tbl.element_id} | page {tbl.page_number}]\n{tbl.markdown}")
        context_sections.append("TABLES:\n" + "\n\n".join(lines))

    if visuals:
        lines = []
        for vis in visuals:
            element_lookup[vis.element_id] = (vis.page_number, vis.bbox, vis.extraction_confidence, "chart")
            dp_text = ", ".join(
                f"{dp.label}={dp.value}{' ' + dp.unit if dp.unit else ''}" for dp in vis.data_points
            )
            lines.append(
                f"[{vis.element_id} | page {vis.page_number}] "
                f"title={vis.chart_title or 'N/A'} | type={vis.visual_type} | "
                f"data_points=[{dp_text}] | ocr={vis.ocr_text.replace(chr(10), ' ')}"
            )
        context_sections.append("CHARTS / VISUALS:\n" + "\n".join(lines))

    if not context_sections:
        return []

    prompt = (
        "You are an expert financial report auditor.\n"
        "Decompose the report elements below into concise, self-contained ATOMIC factual claims.\n"
        "Rules:\n"
        "- Produce claims for ALL available modalities: text, table, and chart.\n"
        "- Every claim MUST reference its exact source_element_id from the brackets (e.g., txt_p1_1, tbl_p1_1, img_p1_1).\n"
        "- Preserve exact numbers, currencies, units, and periods (e.g., Q4 2025, FY2025).\n"
        "- Set extractor_confidence (0.0 to 1.0) reflecting how unambiguously the claim was stated.\n\n"
        + "\n\n".join(context_sections)
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_GeminiClaimBatch,
            temperature=0.0,
        ),
    )

    payload = json.loads(response.text or '{"claims": []}')
    batch = _GeminiClaimBatch.model_validate(payload)

    claims: list[AtomicClaim] = []
    for idx, item in enumerate(batch.claims, start=1):
        meta = element_lookup.get(item.source_element_id)
        if not meta:
            continue
        page_num, bbox, parent_conf, true_modality = meta
        combined_conf = _clamp(parent_conf * item.extractor_confidence)
        claims.append(
            AtomicClaim(
                claim_id=f"clm_{idx:03d}",
                report_id=report_id,
                claim_text=item.claim_text.strip(),
                modality=true_modality,
                source_element_id=item.source_element_id,
                page_number=page_num,
                bbox=bbox,
                entity=item.entity,
                metric=item.metric,
                value=item.value,
                unit=item.unit,
                period=item.period,
                extraction_confidence=combined_conf,
                extraction_method="gemini_structured",
            )
        )
    return claims


def _extract_deterministic(
    report_id: str,
    text_blocks: list[ExtractedTextBlock],
    tables: list[ExtractedTable],
    visuals: list[ExtractedVisual],
) -> list[AtomicClaim]:
    claims: list[AtomicClaim] = []
    counter = 0

    def _next_id() -> str:
        nonlocal counter
        counter += 1
        return f"clm_{counter:03d}"

    # 1. Text claims
    for tb in text_blocks:
        normalized = re.sub(r"\s+", " ", tb.text).strip()
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(normalized) if s.strip()]
        for sent in sentences:
            if len(sent) < 18 or not _FACTUAL_INDICATOR_RE.search(sent):
                continue
            # Skip pure document titles with no numeric/comparative content
            if not re.search(r"\d", sent) and len(sent.split()) < 8:
                continue
            val, unit = _extract_value_unit(sent)
            claims.append(
                AtomicClaim(
                    claim_id=_next_id(),
                    report_id=report_id,
                    claim_text=sent,
                    modality="text",
                    source_element_id=tb.element_id,
                    page_number=tb.page_number,
                    bbox=tb.bbox,
                    entity=_extract_entity(sent),
                    metric=_infer_metric(sent),
                    value=val,
                    unit=unit,
                    period=_extract_period(sent),
                    extraction_confidence=_clamp(tb.extraction_confidence * 0.96),
                    extraction_method="deterministic_fallback",
                )
            )

    # 2. Table claims
    for tbl in tables:
        if not tbl.headers or not tbl.rows:
            continue
        row_label_header = tbl.headers[0] or "Row"
        for row in tbl.rows:
            if not row or not row[0].strip():
                continue
            row_label = row[0].strip()
            for col_idx in range(1, min(len(tbl.headers), len(row))):
                col_header = tbl.headers[col_idx].strip() or f"Column {col_idx + 1}"
                cell_val = row[col_idx].strip()
                if not cell_val or cell_val in {"-", "—", "N/A", "n/a"}:
                    continue
                unit_match = re.search(r"\(([^)]+)\)", col_header)
                unit = unit_match.group(1).strip() if unit_match else ("%" if "%" in cell_val else None)
                clean_col = re.sub(r"\s*\([^)]+\)", "", col_header).strip()
                claim_text = (
                    f"In table on page {tbl.page_number}, {row_label} {clean_col} was {cell_val}"
                    + (f" ({unit})." if unit and unit not in cell_val else ".")
                )
                claims.append(
                    AtomicClaim(
                        claim_id=_next_id(),
                        report_id=report_id,
                        claim_text=claim_text,
                        modality="table",
                        source_element_id=tbl.element_id,
                        page_number=tbl.page_number,
                        bbox=tbl.bbox,
                        entity=row_label if not _PERIOD_RE.search(row_label) else None,
                        metric=clean_col,
                        value=cell_val,
                        unit=unit,
                        period=_extract_period(row_label) or row_label,
                        extraction_confidence=_clamp(tbl.extraction_confidence * 0.98),
                        extraction_method="deterministic_fallback",
                    )
                )

    # 3. Chart / visual claims
    for vis in visuals:
        chart_label = vis.chart_title or f"visual {vis.element_id}"
        if vis.data_points:
            for dp in vis.data_points:
                unit_str = f" {dp.unit}" if dp.unit else ""
                series_str = f" ({dp.series})" if dp.series else ""
                claim_text = (
                    f"Chart '{chart_label}' on page {vis.page_number} indicates "
                    f"{dp.label}{series_str}: {dp.value}{unit_str}."
                )
                claims.append(
                    AtomicClaim(
                        claim_id=_next_id(),
                        report_id=report_id,
                        claim_text=claim_text,
                        modality="chart",
                        source_element_id=vis.element_id,
                        page_number=vis.page_number,
                        bbox=vis.bbox,
                        entity=None,
                        metric=vis.chart_title,
                        value=str(dp.value),
                        unit=dp.unit,
                        period=_extract_period(dp.label) or dp.label,
                        extraction_confidence=_clamp(vis.extraction_confidence),
                        extraction_method="deterministic_fallback",
                    )
                )
        elif vis.ocr_text.strip():
            numeric_lines = [
                line.strip()
                for line in vis.ocr_text.splitlines()
                if line.strip() and re.search(r"\d", line) and line.strip() != vis.chart_title
            ]
            for line in numeric_lines[:8]:
                val, unit = _extract_value_unit(line)
                claim_text = (
                    f"Chart '{chart_label}' on page {vis.page_number} shows OCR reading: '{line}'."
                )
                claims.append(
                    AtomicClaim(
                        claim_id=_next_id(),
                        report_id=report_id,
                        claim_text=claim_text,
                        modality="chart",
                        source_element_id=vis.element_id,
                        page_number=vis.page_number,
                        bbox=vis.bbox,
                        entity=None,
                        metric=vis.chart_title,
                        value=val,
                        unit=unit,
                        period=_extract_period(line),
                        extraction_confidence=_clamp(vis.extraction_confidence * 0.90),
                        extraction_method="deterministic_fallback",
                    )
                )

    return claims


def extract_claims_for_report(
    report_id: str,
    text_blocks: list[ExtractedTextBlock],
    tables: list[ExtractedTable],
    visuals: list[ExtractedVisual],
) -> list[AtomicClaim]:
    """Extract unified atomic claims across text, tables, and charts."""
    settings = get_settings()
    if settings.has_gemini:
        try:
            claims = _extract_with_gemini(report_id, text_blocks, tables, visuals)
            if claims:
                return claims
        except Exception as exc:
            logger.warning("Gemini claim extraction failed for %s, falling back to deterministic: %s", report_id, exc)

    return _extract_deterministic(report_id, text_blocks, tables, visuals)

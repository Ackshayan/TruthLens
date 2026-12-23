import json
import logging
import re
from functools import lru_cache
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion.pdf_parser import RawImageAsset
from app.models.schemas import ChartDataPoint, ExtractedVisual

logger = logging.getLogger(__name__)

# Per ClimateViz insights noted in Research Gap.docx, line/bar chart parsing
# is more reliable than pie/complex/other charts.
_CHART_TYPE_RELIABILITY = {
    "bar_chart": 0.96,
    "line_chart": 0.95,
    "table_image": 0.90,
    "pie_chart": 0.80,
    "other": 0.72,
    "chart_ocr_only": 0.85,
}


class _GeminiChartPoint(BaseModel):
    label: str
    series: str | None = None
    value: str
    unit: str | None = None


class _GeminiChartOutput(BaseModel):
    visual_type: Literal["bar_chart", "line_chart", "pie_chart", "table_image", "other"] = "other"
    chart_title: str | None = None
    data_points: list[_GeminiChartPoint] = Field(default_factory=list)
    summary: str | None = None
    vision_confidence: float = Field(default=0.75, ge=0.0, le=1.0)


@lru_cache(maxsize=1)
def _get_ocr_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _clamp(value: float, low: float = 0.05, high: float = 0.99) -> float:
    return round(max(low, min(high, value)), 3)


def _resolution_factor(width: int, height: int) -> float:
    min_dim = min(width, height)
    if min_dim >= 400:
        return 1.0
    if min_dim >= 220:
        return 0.90
    if min_dim >= 120:
        return 0.78
    return 0.65


def _run_rapidocr(image_path: str) -> tuple[list[str], float]:
    try:
        engine = _get_ocr_engine()
        result, _ = engine(image_path)
    except Exception as exc:
        logger.warning("RapidOCR failed on %s: %s", image_path, exc)
        return [], 0.0

    if not result:
        return [], 0.0

    lines: list[str] = []
    scores: list[float] = []
    for item in result:
        if len(item) >= 3:
            text = str(item[1]).strip()
            try:
                conf = float(item[2])
            except (TypeError, ValueError):
                conf = 0.5
            if text:
                lines.append(text)
                scores.append(conf)

    if not lines:
        return [], 0.0

    mean_conf = sum(scores) / len(scores)
    return lines, round(max(0.0, min(1.0, mean_conf)), 3)


def _parse_number(raw: str) -> float | str:
    cleaned = raw.replace(",", "").replace("$", "").replace("%", "").strip()
    try:
        num = float(cleaned)
        return int(num) if num.is_integer() else num
    except ValueError:
        return raw.strip()


def _heuristic_chart_parse(ocr_lines: list[str]) -> tuple[str | None, list[ChartDataPoint], str | None]:
    if not ocr_lines:
        return None, [], None

    # Pick the longest non-numeric top line as probable chart title
    title: str | None = None
    for line in ocr_lines[:4]:
        if re.search(r"[A-Za-z]{3,}", line) and not re.fullmatch(r"Q[1-4](?:\s+\d{4})?", line.strip()):
            title = line.strip()
            break

    unit: str | None = None
    if title:
        unit_match = re.search(r"\(([^)]+)\)", title)
        if unit_match:
            unit = unit_match.group(1).strip()

    points: list[ChartDataPoint] = []
    seen_labels: set[str] = set()

    # Pattern 1: "Label: 123" or "Q1 2025 120" or "Q1 - $120M"
    inline_re = re.compile(
        r"^(Q[1-4](?:\s+\d{4})?|[A-Za-z][A-Za-z0-9\s/]{0,20}?)[\s:=\-]+([\$€£]?\d+(?:[,\.]\d+)?\s*(?:%|M|B|K|million|billion)?)$",
        re.IGNORECASE,
    )
    label_only_re = re.compile(r"^(Q[1-4](?:\s+\d{4})?|\d{4}|FY\s?\d{2,4}|[A-Z][a-z]{2,9})$")
    num_only_re = re.compile(r"^[\$€£]?\d+(?:[,\.]\d+)?\s*(?:%|M|B|K)?$")

    unpaired_labels: list[str] = []
    unpaired_nums: list[str] = []

    for line in ocr_lines:
        s = line.strip()
        if s == title:
            continue
        m = inline_re.match(s)
        if m:
            lbl = m.group(1).strip()
            val_raw = m.group(2).strip()
            if lbl not in seen_labels:
                seen_labels.add(lbl)
                points.append(
                    ChartDataPoint(
                        label=lbl,
                        value=_parse_number(val_raw),
                        unit=unit,
                    )
                )
            continue

        if label_only_re.match(s):
            unpaired_labels.append(s)
        elif num_only_re.match(s):
            unpaired_nums.append(s)

    # Pattern 2: If RapidOCR returned separate label tokens and value tokens (common in bar charts),
    # pair them only when counts match cleanly.
    if not points and unpaired_labels and len(unpaired_labels) == len(unpaired_nums):
        for lbl, val_raw in zip(unpaired_labels, unpaired_nums):
            if lbl not in seen_labels:
                seen_labels.add(lbl)
                points.append(
                    ChartDataPoint(
                        label=lbl,
                        value=_parse_number(val_raw),
                        unit=unit,
                    )
                )

    summary = None
    if points:
        preview = ", ".join(f"{p.label}={p.value}" for p in points[:6])
        summary = f"OCR extracted {len(points)} data point(s): {preview}."
    elif title:
        summary = f"OCR detected visual titled '{title}'."

    return title, points, summary


def _analyze_with_gemini(image_path: str, ocr_lines: list[str]) -> _GeminiChartOutput:
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)

    ocr_context = "\n".join(ocr_lines) if ocr_lines else "(no OCR text detected)"
    prompt = (
        "You are an expert financial document auditor analyzing an embedded chart, graph, or visual.\n"
        "Extract its visual type, title, structured data points (exact labels, numeric values, units), "
        "a concise factual summary, and your own vision_confidence (0.0 to 1.0) reflecting legibility "
        "and parsing certainty.\n\n"
        f"Supporting OCR lines:\n{ocr_context}"
    )

    with Image.open(image_path) as img:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=[prompt, img],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_GeminiChartOutput,
                temperature=0.0,
            ),
        )

    raw_text = response.text or "{}"
    payload = json.loads(raw_text)
    return _GeminiChartOutput.model_validate(payload)


def analyze_visual(asset: RawImageAsset) -> ExtractedVisual:
    """Run RapidOCR and (when configured) Gemini Vision to parse an extracted visual."""
    settings = get_settings()
    ocr_lines, ocr_conf = _run_rapidocr(str(asset.image_path))
    ocr_text = "\n".join(ocr_lines)
    res_factor = _resolution_factor(asset.width, asset.height)

    if settings.has_gemini:
        try:
            g_out = _analyze_with_gemini(str(asset.image_path), ocr_lines)
            type_factor = _CHART_TYPE_RELIABILITY.get(g_out.visual_type, 0.72)
            base_signal = (0.45 * ocr_conf + 0.55 * g_out.vision_confidence) if ocr_conf > 0 else g_out.vision_confidence
            extraction_conf = _clamp(base_signal * type_factor * res_factor)

            data_points = [
                ChartDataPoint(
                    label=dp.label,
                    series=dp.series,
                    value=_parse_number(dp.value),
                    unit=dp.unit,
                )
                for dp in g_out.data_points
            ]
            return ExtractedVisual(
                element_id=asset.element_id,
                page_number=asset.page_number,
                image_path=str(asset.image_path),
                image_url=asset.image_url,
                width=asset.width,
                height=asset.height,
                bbox=asset.bbox,
                visual_type=g_out.visual_type,
                ocr_text=ocr_text,
                ocr_confidence=ocr_conf,
                chart_title=g_out.chart_title,
                data_points=data_points,
                summary=g_out.summary,
                extraction_confidence=extraction_conf,
                extraction_method="gemini_vision+rapidocr",
            )
        except Exception as exc:
            logger.warning("Gemini Vision failed for %s, falling back to RapidOCR: %s", asset.element_id, exc)

    title, points, summary = _heuristic_chart_parse(ocr_lines)
    base_ocr = ocr_conf if ocr_conf > 0 else 0.30
    fallback_conf = round(min(0.85, max(0.25, base_ocr * 0.85 * res_factor)), 3)

    return ExtractedVisual(
        element_id=asset.element_id,
        page_number=asset.page_number,
        image_path=str(asset.image_path),
        image_url=asset.image_url,
        width=asset.width,
        height=asset.height,
        bbox=asset.bbox,
        visual_type="chart_ocr_only",
        ocr_text=ocr_text,
        ocr_confidence=ocr_conf,
        chart_title=title,
        data_points=points,
        summary=summary,
        extraction_confidence=fallback_conf,
        extraction_method="rapidocr_fallback",
    )

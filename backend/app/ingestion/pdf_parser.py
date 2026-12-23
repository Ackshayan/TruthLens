from dataclasses import dataclass, field
from pathlib import Path
import re

import fitz  # PyMuPDF
import pdfplumber
from PIL import Image

from app.models.schemas import BoundingBox, ExtractedTable, ExtractedTextBlock


@dataclass
class RawImageAsset:
    element_id: str
    page_number: int
    image_path: Path
    image_url: str
    width: int
    height: int
    bbox: BoundingBox | None = None


@dataclass
class ParsedPdfResult:
    page_count: int
    text_blocks: list[ExtractedTextBlock] = field(default_factory=list)
    tables: list[ExtractedTable] = field(default_factory=list)
    image_assets: list[RawImageAsset] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _clean_cell(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _table_to_markdown(headers: list[str], rows: list[list[str]]) -> str:
    if not headers and not rows:
        return ""
    col_count = max(len(headers), max((len(r) for r in rows), default=0))
    norm_headers = headers + [""] * (col_count - len(headers))
    lines = [
        "| " + " | ".join(norm_headers) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in rows:
        norm_row = row + [""] * (col_count - len(row))
        lines.append("| " + " | ".join(norm_row) + " |")
    return "\n".join(lines)


def _center_in_bbox(block_bbox: BoundingBox, table_bbox: BoundingBox, pad: float = 2.0) -> bool:
    cx = (block_bbox.x0 + block_bbox.x1) / 2.0
    cy = (block_bbox.y0 + block_bbox.y1) / 2.0
    return (
        (table_bbox.x0 - pad) <= cx <= (table_bbox.x1 + pad)
        and (table_bbox.y0 - pad) <= cy <= (table_bbox.y1 + pad)
    )


def _is_trivial_text(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < 4:
        return True
    if re.fullmatch(r"(page\s+)?\d+(\s*(of|/)\s*\d+)?", stripped, flags=re.IGNORECASE):
        return True
    return False


def _compute_table_confidence(headers: list[str], rows: list[list[str]]) -> float:
    all_cells = headers + [cell for row in rows for cell in row]
    if not all_cells:
        return 0.75
    non_empty = sum(1 for c in all_cells if c.strip())
    ratio = non_empty / len(all_cells)
    return round(0.75 + 0.23 * ratio, 3)


def parse_pdf(
    pdf_path: Path,
    report_id: str,
    extracted_dir: Path,
    min_image_dim: int = 80,
) -> ParsedPdfResult:
    """Extract tables, text blocks, and embedded images/charts from a PDF."""
    report_extract_dir = extracted_dir / report_id
    report_extract_dir.mkdir(parents=True, exist_ok=True)

    text_blocks: list[ExtractedTextBlock] = []
    tables: list[ExtractedTable] = []
    image_assets: list[RawImageAsset] = []
    warnings: list[str] = []

    table_bboxes_by_page: dict[int, list[BoundingBox]] = {}
    table_counter = 0
    text_counter = 0
    image_counter = 0

    # 1. Extract tables first via pdfplumber so text blocks inside tables can be skipped.
    with pdfplumber.open(str(pdf_path)) as plumber_pdf:
        page_count = len(plumber_pdf.pages)
        for page_idx, plumber_page in enumerate(plumber_pdf.pages, start=1):
            page_table_bboxes: list[BoundingBox] = []
            try:
                found_tables = plumber_page.find_tables() or []
            except Exception as exc:
                warnings.append(f"Table detection failed on page {page_idx}: {exc}")
                found_tables = []

            for tbl in found_tables:
                raw_rows = tbl.extract() or []
                cleaned_rows = [
                    [_clean_cell(cell) for cell in row]
                    for row in raw_rows
                    if any(_clean_cell(cell) for cell in row)
                ]
                if len(cleaned_rows) < 2:
                    continue

                headers = cleaned_rows[0]
                body_rows = cleaned_rows[1:]
                bbox = (
                    BoundingBox(
                        x0=round(float(tbl.bbox[0]), 2),
                        y0=round(float(tbl.bbox[1]), 2),
                        x1=round(float(tbl.bbox[2]), 2),
                        y1=round(float(tbl.bbox[3]), 2),
                    )
                    if tbl.bbox
                    else None
                )
                if bbox:
                    page_table_bboxes.append(bbox)

                table_counter += 1
                tables.append(
                    ExtractedTable(
                        element_id=f"tbl_p{page_idx}_{table_counter}",
                        page_number=page_idx,
                        headers=headers,
                        rows=body_rows,
                        markdown=_table_to_markdown(headers, body_rows),
                        bbox=bbox,
                        extraction_confidence=_compute_table_confidence(headers, body_rows),
                    )
                )

            table_bboxes_by_page[page_idx] = page_table_bboxes

    # 2. Extract text blocks and embedded images via PyMuPDF (fitz).
    with fitz.open(str(pdf_path)) as doc:
        page_count = max(page_count, len(doc))
        for page_idx, page in enumerate(doc, start=1):
            page_rect = page.rect
            page_area = max(1.0, page_rect.width * page_rect.height)
            raw_page_text = (page.get_text("text") or "").strip()

            page_images = page.get_images(full=True)
            has_large_image = False
            seen_xrefs: set[int] = set()

            for img_info in page_images:
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)

                rects = page.get_image_rects(xref)
                primary_rect = rects[0] if rects else None
                if primary_rect:
                    rect_area = primary_rect.width * primary_rect.height
                    if rect_area / page_area >= 0.55:
                        has_large_image = True

                try:
                    extracted = doc.extract_image(xref)
                except Exception as exc:
                    warnings.append(f"Failed to extract image xref {xref} on page {page_idx}: {exc}")
                    continue

                if not extracted or "image" not in extracted:
                    continue

                img_w = int(extracted.get("width", 0))
                img_h = int(extracted.get("height", 0))
                if img_w < min_image_dim or img_h < min_image_dim:
                    continue

                image_counter += 1
                element_id = f"img_p{page_idx}_{image_counter}"
                out_path = report_extract_dir / f"{element_id}.png"

                try:
                    from io import BytesIO

                    with Image.open(BytesIO(extracted["image"])) as pil_img:
                        if pil_img.mode not in ("RGB", "RGBA"):
                            pil_img = pil_img.convert("RGB")
                        pil_img.save(out_path, format="PNG")
                        img_w, img_h = pil_img.size
                except Exception as exc:
                    warnings.append(f"Failed to save PNG for image {element_id} on page {page_idx}: {exc}")
                    continue

                bbox = (
                    BoundingBox(
                        x0=round(float(primary_rect.x0), 2),
                        y0=round(float(primary_rect.y0), 2),
                        x1=round(float(primary_rect.x1), 2),
                        y1=round(float(primary_rect.y1), 2),
                    )
                    if primary_rect
                    else None
                )

                image_assets.append(
                    RawImageAsset(
                        element_id=element_id,
                        page_number=page_idx,
                        image_path=out_path,
                        image_url=f"/static/extracted/{report_id}/{element_id}.png",
                        width=img_w,
                        height=img_h,
                        bbox=bbox,
                    )
                )

            is_scanned_page = len(raw_page_text) < 40 and has_large_image
            if is_scanned_page:
                warnings.append(
                    f"Page {page_idx} appears scanned (minimal native text with a large embedded image); "
                    "extraction certainty lowered."
                )

            page_table_bboxes = table_bboxes_by_page.get(page_idx, [])
            for block in page.get_text("blocks") or []:
                # block tuple: (x0, y0, x1, y1, text, block_no, block_type)
                if len(block) < 7 or block[6] != 0:
                    continue
                x0, y0, x1, y1, raw_text = block[:5]
                cleaned_text = re.sub(r"[ \t]+", " ", str(raw_text)).strip()
                if _is_trivial_text(cleaned_text):
                    continue

                block_bbox = BoundingBox(
                    x0=round(float(x0), 2),
                    y0=round(float(y0), 2),
                    x1=round(float(x1), 2),
                    y1=round(float(y1), 2),
                )
                if any(_center_in_bbox(block_bbox, tb) for tb in page_table_bboxes):
                    continue

                text_counter += 1
                text_blocks.append(
                    ExtractedTextBlock(
                        element_id=f"txt_p{page_idx}_{text_counter}",
                        page_number=page_idx,
                        text=cleaned_text,
                        bbox=block_bbox,
                        is_scanned_page=is_scanned_page,
                        extraction_confidence=0.65 if is_scanned_page else 0.98,
                    )
                )

    return ParsedPdfResult(
        page_count=page_count,
        text_blocks=text_blocks,
        tables=tables,
        image_assets=image_assets,
        warnings=warnings,
    )

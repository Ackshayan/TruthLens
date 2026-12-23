from io import BytesIO
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
        if bold
        else ["arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _render_revenue_bar_chart_png() -> bytes:
    """Create a crisp high-resolution bar chart PNG readable by RapidOCR and Vision LLMs."""
    width, height = 960, 500
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(30, bold=True)
    label_font = _load_font(24, bold=True)
    value_font = _load_font(24, bold=True)
    axis_font = _load_font(20, bold=False)

    # Light outer frame
    draw.rectangle([8, 8, width - 8, height - 8], outline=(203, 213, 225), width=2)

    # Chart title
    draw.text((170, 26), "Acme Quarterly Revenue FY2025 ($M)", fill=(15, 23, 42), font=title_font)

    # Plot bounds
    plot_left, plot_top, plot_right, plot_bottom = 110, 95, 900, 415
    max_val = 220

    # Grid lines & Y-axis ticks
    for tick in (0, 50, 100, 150, 200):
        y = plot_bottom - int((tick / max_val) * (plot_bottom - plot_top))
        draw.line([(plot_left, y), (plot_right, y)], fill=(226, 232, 240), width=2)
        draw.text((52, y - 12), f"${tick}", fill=(71, 85, 105), font=axis_font)

    # Axes
    draw.line([(plot_left, plot_top), (plot_left, plot_bottom)], fill=(51, 65, 85), width=3)
    draw.line([(plot_left, plot_bottom), (plot_right, plot_bottom)], fill=(51, 65, 85), width=3)

    data = [
        ("Q1 2025", 120, (37, 99, 235)),
        ("Q2 2025", 145, (29, 78, 216)),
        ("Q3 2025", 160, (30, 64, 175)),
        ("Q4 2025", 190, (14, 116, 144)),
    ]

    bar_width = 110
    gap = 65
    start_x = plot_left + 70

    for idx, (label, value, color) in enumerate(data):
        x0 = start_x + idx * (bar_width + gap)
        x1 = x0 + bar_width
        bar_height = int((value / max_val) * (plot_bottom - plot_top))
        y0 = plot_bottom - bar_height
        draw.rectangle([x0, y0, x1, plot_bottom - 2], fill=color, outline=(15, 23, 42), width=2)
        # Value label directly above bar
        draw.text((x0 + 26, y0 - 34), f"${value}M", fill=(15, 23, 42), font=value_font)
        # X-axis label below bar
        draw.text((x0 + 10, plot_bottom + 14), label, fill=(30, 41, 59), font=label_font)

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_sample_finance_pdf(output_path: Path) -> Path:
    """Build a single-page multimodal finance PDF with narrative text, a ruled table, and an embedded chart."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # US Letter

    # Header band
    page.draw_rect(fitz.Rect(36, 32, 576, 86), color=None, fill=(0.06, 0.09, 0.16))
    page.insert_text(
        fitz.Point(52, 58),
        "Acme Corp FY2025 Financial Performance Report",
        fontsize=16,
        fontname="helv",
        color=(1, 1, 1),
    )
    page.insert_text(
        fitz.Point(52, 75),
        "AI-Generated Executive Summary  |  Sample Audit Target for TruthLens",
        fontsize=9.5,
        fontname="helv",
        color=(0.75, 0.82, 0.93),
    )

    # Narrative text block
    narrative = (
        "Acme Corp reported total FY2025 revenue of $615 million, representing year-over-year "
        "growth of 18.2%. Operating margin expanded to 24.5% in Q4 2025 driven by enterprise "
        "cloud subscriptions and lower customer acquisition costs. Management stated that "
        "Q4 2025 revenue reached $195 million following strong North American renewals. "
        "Total free cash flow for FY2025 stood at $112 million, up 14.0% from FY2024."
    )
    page.insert_textbox(
        fitz.Rect(42, 104, 570, 200),
        narrative,
        fontsize=10.5,
        fontname="helv",
        color=(0.12, 0.16, 0.23),
        lineheight=1.35,
    )

    # Section label for table
    page.insert_text(
        fitz.Point(42, 214),
        "Table 1: Quarterly Financial Breakdown (FY2025)",
        fontsize=11.5,
        fontname="helv",
        color=(0.06, 0.09, 0.16),
    )

    # Draw ruled table so pdfplumber extracts every header and row deterministically
    col_x = [42, 162, 298, 440, 570]
    row_y = [226, 254, 282, 310, 338, 366]
    table_data = [
        ["Quarter", "Revenue ($M)", "Operating Margin (%)", "YoY Growth (%)"],
        ["Q1 2025", "120", "19.8%", "15.1%"],
        ["Q2 2025", "145", "21.4%", "17.6%"],
        ["Q3 2025", "160", "22.9%", "18.8%"],
        ["Q4 2025", "190", "24.5%", "20.4%"],
    ]

    # Header background fill
    page.draw_rect(fitz.Rect(col_x[0], row_y[0], col_x[-1], row_y[1]), color=None, fill=(0.90, 0.94, 0.99))

    # Horizontal and vertical grid lines
    for y in row_y:
        page.draw_line(fitz.Point(col_x[0], y), fitz.Point(col_x[-1], y), color=(0.39, 0.45, 0.55), width=0.8)
    for x in col_x:
        page.draw_line(fitz.Point(x, row_y[0]), fitz.Point(x, row_y[-1]), color=(0.39, 0.45, 0.55), width=0.8)

    # Insert cell text centered vertically
    for r_idx, row in enumerate(table_data):
        for c_idx, cell in enumerate(row):
            cell_rect = fitz.Rect(col_x[c_idx] + 6, row_y[r_idx] + 7, col_x[c_idx + 1] - 4, row_y[r_idx + 1] - 4)
            page.insert_textbox(
                cell_rect,
                cell,
                fontsize=9.8 if r_idx == 0 else 9.5,
                fontname="helv",
                color=(0.06, 0.09, 0.16),
                align=fitz.TEXT_ALIGN_CENTER if c_idx > 0 else fitz.TEXT_ALIGN_LEFT,
            )

    # Section label for chart
    page.insert_text(
        fitz.Point(42, 404),
        "Figure 1: Quarterly Revenue Trajectory (FY2025)",
        fontsize=11.5,
        fontname="helv",
        color=(0.06, 0.09, 0.16),
    )

    chart_bytes = _render_revenue_bar_chart_png()
    chart_rect = fitz.Rect(42, 418, 570, 693)
    page.insert_image(chart_rect, stream=chart_bytes)

    # Footer note
    page.insert_text(
        fitz.Point(42, 725),
        "Note: Narrative claims Q4 2025 revenue of $195M while Table 1 and Figure 1 report $190M "
        "(intentional mismatch for internal consistency testing in Phase 3).",
        fontsize=8.2,
        fontname="helv",
        color=(0.39, 0.45, 0.55),
    )

    doc.save(str(output_path))
    doc.close()
    return output_path


if __name__ == "__main__":
    default_out = Path(__file__).resolve().parent.parent / "sample_data" / "acme_fy2025_financial_report.pdf"
    generated = build_sample_finance_pdf(default_out)
    print(f"Generated sample PDF at: {generated}")

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from tests.generate_sample_pdf import build_sample_finance_pdf

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["phase"] == 1
    assert body["capabilities"]["ocr_engine"] == "rapidocr"


def test_ingest_multimodal_sample_pdf(tmp_path: Path):
    sample_pdf = tmp_path / "acme_fy2025_sample.pdf"
    build_sample_finance_pdf(sample_pdf)

    with sample_pdf.open("rb") as f:
        resp = client.post(
            "/api/reports/ingest",
            files={"file": ("acme_fy2025_sample.pdf", f, "application/pdf")},
        )

    assert resp.status_code == 200, resp.text
    report = resp.json()
    report_id = report["report_id"]

    assert report["page_count"] == 1
    assert len(report["text_blocks"]) >= 1
    assert len(report["tables"]) >= 1
    assert len(report["visuals"]) >= 1

    # Table parsing check
    first_table = report["tables"][0]
    assert len(first_table["headers"]) == 4
    assert len(first_table["rows"]) == 4
    assert "190" in first_table["markdown"]

    # Visual + OCR check
    first_visual = report["visuals"][0]
    assert first_visual["ocr_text"].strip() != ""
    assert 0.0 < first_visual["extraction_confidence"] <= 1.0

    # Unified atomic claims across ALL THREE modalities
    claims = report["claims"]
    assert len(claims) > 0
    modalities_found = {c["modality"] for c in claims}
    assert modalities_found == {"text", "table", "chart"}, f"Got modalities: {modalities_found}"

    for claim in claims:
        assert claim["page_number"] >= 1
        assert 0.0 < claim["extraction_confidence"] <= 1.0
        assert claim["claim_text"].strip() != ""

    # List & get endpoints
    list_resp = client.get("/api/reports")
    assert list_resp.status_code == 200
    ids = [item["report_id"] for item in list_resp.json()]
    assert report_id in ids

    get_resp = client.get(f"/api/reports/{report_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["report_id"] == report_id

    # Static extracted image is served
    img_resp = client.get(first_visual["image_url"])
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"].startswith("image/")


def test_ingest_rejects_non_pdf():
    resp = client.post(
        "/api/reports/ingest",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert resp.status_code == 400

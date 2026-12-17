from io import BytesIO

from pypdf import PdfWriter

from app.services import document_parser


def make_blank_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_scanned_page_uses_ocr(monkeypatch):
    monkeypatch.setattr(
        document_parser.pytesseract,
        "image_to_string",
        lambda image, lang="eng": "Claim Number: CLM-1001",
    )

    result = document_parser.extract_pdf_text(make_blank_pdf())

    assert result["ocr_used"] is True
    assert result["ocr_pages"] == [1]
    assert "CLM-1001" in result["extracted_text"]
    assert result["needs_ocr"] is False


def test_unreadable_scanned_page_is_reported(monkeypatch):
    monkeypatch.setattr(
        document_parser.pytesseract,
        "image_to_string",
        lambda image, lang="eng": "",
    )

    result = document_parser.extract_pdf_text(make_blank_pdf())

    assert result["pages_needing_ocr"] == [1]
    assert result["needs_ocr"] is True

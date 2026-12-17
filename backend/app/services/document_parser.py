from io import BytesIO
from pathlib import Path
import re
import hashlib

import pypdfium2 as pdfium
import pytesseract
from pypdf import PdfReader


MAX_PDF_PAGES = 100
MAX_EXTRACTED_CHARS = 100_000
OCR_DPI_SCALE = 2.0

TESSERACT_EXE = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if TESSERACT_EXE.is_file():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_EXE)


def _ocr_page(pdf_page) -> str:
    bitmap = pdf_page.render(scale=OCR_DPI_SCALE)
    try:
        image = bitmap.to_pil().convert("L")
        return pytesseract.image_to_string(image, lang="eng").strip()
    finally:
        bitmap.close()


def _assess_page_quality(text: str) -> dict:
    """Estimate extracted-text usability; this is not OCR confidence."""
    text = (text or "").strip()

    if not text:
        return {
            "quality_score": 0,
            "quality_status": "unreadable",
            "word_count": 0,
            "character_count": 0,
        }

    words = re.findall(r"\b[\w'-]+\b", text)
    alphanumeric = sum(char.isalnum() for char in text)
    visible = sum(not char.isspace() for char in text)

    word_score = min(len(words) / 20, 1.0) * 60
    character_score = min(len(text) / 200, 1.0) * 25
    readability_score = (
        (alphanumeric / visible) * 15 if visible else 0
    )

    score = round(min(100, word_score + character_score + readability_score))

    if len(text) < 20 or len(words) < 4 or score < 25:
        status = "low_quality"
    elif score < 55:
        status = "review_recommended"
    else:
        status = "usable"

    return {
        "quality_score": score,
        "quality_status": status,
        "word_count": len(words),
        "character_count": len(text),
    }


def _find_duplicate_pages(pages: list) -> list:
    """Identify exact duplicate extracted page text."""
    seen = {}
    duplicates = []

    for item in pages:
        normalized = " ".join((item.get("text") or "").lower().split())

        if not normalized:
            item["duplicate_of_page"] = None
            continue

        fingerprint = hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()

        original_page = seen.get(fingerprint)

        if original_page is not None:
            item["duplicate_of_page"] = original_page
            duplicates.append({
                "page": item["page"],
                "duplicate_of_page": original_page,
            })
        else:
            seen[fingerprint] = item["page"]
            item["duplicate_of_page"] = None

    return duplicates


def extract_pdf_text(content: bytes) -> dict:
    pdfium_document = None

    try:
        reader = PdfReader(BytesIO(content), strict=False)

        if reader.is_encrypted:
            try:
                if reader.decrypt("") == 0:
                    raise ValueError(
                        "Password-protected PDFs are not supported."
                    )
            except Exception as exc:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                ) from exc

        page_count = len(reader.pages)

        if page_count == 0:
            raise ValueError("The PDF contains no pages.")

        if page_count > MAX_PDF_PAGES:
            raise ValueError(
                f"PDF exceeds the {MAX_PDF_PAGES}-page limit."
            )

        extracted_pages = []
        ocr_pages = []
        pages_needing_ocr = []

        try:
            for page_number, page in enumerate(reader.pages, start=1):
                page_text = (page.extract_text() or "").strip()
                extraction_method = "native_text"

                if not page_text:
                    extraction_method = "ocr"

                    try:
                        if pdfium_document is None:
                            pdfium_document = pdfium.PdfDocument(content)

                        page_text = _ocr_page(
                            pdfium_document[page_number - 1]
                        )
                    except Exception as exc:
                        raise ValueError(
                            f"OCR failed on PDF page {page_number}: {exc}"
                        ) from exc

                    if page_text:
                        ocr_pages.append(page_number)
                    else:
                        pages_needing_ocr.append(page_number)
                        extraction_method = "unreadable"

                quality = _assess_page_quality(page_text)

                extracted_pages.append({
                    "page": page_number,
                    "text": page_text,
                    "extraction_method": extraction_method,
                    **quality,
                })
        finally:
            if pdfium_document is not None:
                pdfium_document.close()

        duplicates = _find_duplicate_pages(extracted_pages)

        full_text = "\n\n".join(
            f"--- Page {item['page']} ---\n{item['text']}"
            for item in extracted_pages
        )

        quality_counts = {
            status: sum(
                1 for item in extracted_pages
                if item["quality_status"] == status
            )
            for status in (
                "usable",
                "review_recommended",
                "low_quality",
                "unreadable",
            )
        }

        return {
            "page_count": page_count,
            "pages": extracted_pages,
            "extracted_text": full_text[:MAX_EXTRACTED_CHARS],
            "extracted_characters": len(full_text),
            "truncated": len(full_text) > MAX_EXTRACTED_CHARS,
            "needs_ocr": not any(item["text"].strip() for item in extracted_pages),
            "ocr_used": bool(ocr_pages),
            "ocr_pages": ocr_pages,
            "pages_needing_ocr": pages_needing_ocr,
            "duplicate_pages": duplicates,
            "duplicate_page_count": len(duplicates),
            "quality_summary": quality_counts,
            "review_required": any(
                item["quality_status"] != "usable"
                for item in extracted_pages
            ),
        }

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "The file could not be read as a valid PDF."
        ) from exc

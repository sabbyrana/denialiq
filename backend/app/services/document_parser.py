
from io import BytesIO

from pypdf import PdfReader


MAX_PDF_PAGES = 100
MAX_EXTRACTED_CHARS = 100_000


def extract_pdf_text(content: bytes) -> dict:
    try:
        reader = PdfReader(BytesIO(content), strict=False)

        if reader.is_encrypted:
            try:
                result = reader.decrypt("")
                if result == 0:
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

        for page_number, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""

            extracted_pages.append({
                "page": page_number,
                "text": page_text,
            })

        full_text = "\n\n".join(
            f"--- Page {item['page']} ---\n{item['text']}"
            for item in extracted_pages
        )

        truncated = len(full_text) > MAX_EXTRACTED_CHARS

        return {
            "page_count": page_count,
            "pages": extracted_pages,
            "extracted_text": full_text[:MAX_EXTRACTED_CHARS],
            "extracted_characters": len(full_text),
            "truncated": truncated,
            "needs_ocr": not bool(full_text.strip()),
        }

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "The file could not be read as a valid PDF."
        ) from exc

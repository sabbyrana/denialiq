
import json
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.document_extraction import DocumentExtraction
from app.models.document_claim_link import DocumentClaimLink
from app.models.claim import Claim
from app.services.document_parser import extract_pdf_text
from app.services.claim_extraction import extract_claim_fields_from_pages
from app.services.document_classification import classify_document

router = APIRouter(prefix="/documents", tags=["Documents"])

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "uploads"
MAX_FILE_SIZE = 10 * 1024 * 1024


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    filename = Path(file.filename or "document.pdf").name

    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=415,
            detail="Only PDF files are supported.",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="PDF exceeds the 10 MB upload limit.",
        )

    try:
        extraction = extract_pdf_text(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    document_id = str(uuid4())

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    file_path = UPLOAD_DIR / f"{document_id}.pdf"
    metadata_path = UPLOAD_DIR / f"{document_id}.json"

    try:
        file_path.write_bytes(content)

        metadata_path.write_text(
            json.dumps({
                "original_filename": filename,
                "file_size_bytes": len(content),
            }),
            encoding="utf-8",
        )
    except OSError as exc:
        file_path.unlink(missing_ok=True)
        metadata_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="The uploaded document could not be saved.",
        ) from exc

    return {
        "message": "PDF uploaded and processed.",
        "document_id": document_id,
        "original_filename": filename,
        "file_size_bytes": len(content),
        "status": "needs_ocr" if extraction["needs_ocr"] else "text_extracted",
        **extraction,
    }


@router.post("/{document_id}/extract-claim")
def extract_document_claim(
    document_id: str,
    db: Session = Depends(get_db),
):
    file_path = UPLOAD_DIR / f"{document_id}.pdf"
    metadata_path = UPLOAD_DIR / f"{document_id}.json"

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Uploaded document not found.",
        )

    try:
        metadata = {}

        if metadata_path.exists():
            metadata = json.loads(
                metadata_path.read_text(encoding="utf-8")
            )

        original_filename = metadata.get(
            "original_filename",
            file_path.name,
        )

        content = file_path.read_bytes()
        extraction = extract_pdf_text(content)

        if extraction["needs_ocr"]:
            raise HTTPException(
                status_code=422,
                detail="This PDF contains no extractable text. OCR is required.",
            )

        result = extract_claim_fields_from_pages(
            extraction["pages"]
        )

        document_text = "\n\n".join(
            page.get("text", "")
            for page in extraction["pages"]
            if isinstance(page, dict)
            and isinstance(page.get("text"), str)
        )

        document_classification = classify_document(
            document_text,
            extraction["pages"],
        )

        page_metadata = {
            "document_classification": document_classification,
            "page_count": extraction["page_count"],
            "extraction_method": "pypdf_text",
            "truncated": extraction["truncated"],
            "extracted_characters": extraction["extracted_characters"],
            "ocr_used": False,
        }

        record = DocumentExtraction(
            document_id=document_id,
            original_filename=original_filename,
            extracted_data=result["extracted_data"],
            missing_fields=result["missing_fields"],
            field_evidence=result["field_evidence"],
            page_metadata=page_metadata,
            status=result["status"],
            model_name=result["model_name"],
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return {
            "message": "Claim extraction completed and saved.",
            "extraction_id": record.id,
            "document_id": document_id,
            "original_filename": original_filename,
            **result,
            "page_metadata": page_metadata,
            "created_at": record.created_at,
        }

    except HTTPException:
        raise

    except Exception as exc:
        db.rollback()

        print(
            f"CLAIM EXTRACTION ERROR: {type(exc).__name__}: {exc}"
        )

        raise HTTPException(
            status_code=502,
            detail="Claim extraction failed. Check backend logs.",
        ) from exc


@router.post(
    "/extractions/{extraction_id}/claims/{claim_number}",
    status_code=201,
)
def link_extraction_to_claim(
    extraction_id: int,
    claim_number: str,
    db: Session = Depends(get_db),
):
    extraction = db.query(DocumentExtraction).filter(
        DocumentExtraction.id == extraction_id
    ).first()

    if not extraction:
        raise HTTPException(
            status_code=404,
            detail="Document extraction not found.",
        )

    claim = db.query(Claim).filter(
        Claim.claim_number == claim_number
    ).first()

    if not claim:
        raise HTTPException(
            status_code=404,
            detail="Claim not found.",
        )

    existing_link = db.query(DocumentClaimLink).filter(
        DocumentClaimLink.extraction_id == extraction_id
    ).first()

    if existing_link:
        raise HTTPException(
            status_code=409,
            detail="This extraction is already linked to a claim.",
        )

    link = DocumentClaimLink(
        extraction_id=extraction_id,
        claim_id=claim.id,
    )

    try:
        db.add(link)
        db.commit()
        db.refresh(link)

        return {
            "message": "Document linked to claim successfully.",
            "link_id": link.id,
            "extraction_id": extraction.id,
            "document_id": extraction.document_id,
            "claim_number": claim.claim_number,
            "claim_id": claim.id,
            "field_evidence": extraction.field_evidence,
            "page_metadata": extraction.page_metadata,
        }

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This extraction has already been linked.",
        ) from exc

    except Exception as exc:
        db.rollback()
        print(f"DOCUMENT LINK ERROR: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Unable to link document to claim.",
        ) from exc

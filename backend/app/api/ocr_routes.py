"""
ocr_routes.py
POST /api/ocr/extract  — Extract and validate text from an uploaded image
"""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.core.caie_syllabus import OutOfSyllabusError
from app.core.dependencies import get_llm_service
from app.models.schemas import OCRResult
from app.services.llm_service import LLMService
from app.services.ocr_service import OCRService, OCRValidationError
from app.utils.helpers import extract_base64_from_file

router = APIRouter(prefix="/api/ocr", tags=["OCR"])
MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024


def get_ocr_service(
    llm_service: LLMService = Depends(get_llm_service),
) -> OCRService:
    return OCRService(llm_service=llm_service)


@router.post("/extract", response_model=OCRResult)
async def extract_text_from_image(
    image: UploadFile = File(...),
    mode: str = Form("auto"),                       # "printed" | "handwriting" | "math" | "auto"
    subject: Optional[str] = Form(None),            # Optional CAIE O-Level subject key/alias
    purpose: Literal["question", "answer"] = Form("question"),
    ocr_service: OCRService = Depends(get_ocr_service),
):
    """
    Extract text from an uploaded image using the multi-tier OCR pipeline,
    then enforce two validation gates:
    1. Image must contain readable text or mathematical equations.
    2. Extracted text must be relevant to our supported CAIE O-Level subjects.
    """
    if image.content_type and not image.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Upload an image file.")

    try:
        content = await image.read(MAX_IMAGE_SIZE_BYTES + 1)
        if len(content) > MAX_IMAGE_SIZE_BYTES:
            raise HTTPException(status_code=413, detail="Image must be 10 MB or smaller.")
        base64_img = extract_base64_from_file(content)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read image: {e}")

    try:
        result = ocr_service.extract_text_from_base64(base64_img, mode=mode)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR extraction failed: {e}")

    try:
        ocr_service.validate_extracted_text(
            result.raw_text,
            subject=subject,
            purpose=purpose,
        )
    except OCRValidationError as exc:
        return JSONResponse(
            status_code=422,
            content={
                "detail": exc.message,
                "code": exc.code,
                "reason": exc.reason,
            },
        )
    except OutOfSyllabusError as exc:
        return JSONResponse(
            status_code=422,
            content={
                "detail": str(exc),
                "code": "INVALID_SUBJECT",
                "reason": str(exc),
            },
        )

    return result

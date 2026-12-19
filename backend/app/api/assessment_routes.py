"""Routes for opt-in student answer assessment and assessment history."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.core.dependencies import get_llm_service
from app.models.schemas import (
    AssessmentEvaluation,
    AssessmentHistoryResponse,
    AssessmentProgressResponse,
    AssessmentRequest,
)
from app.services.assessment_progress_service import build_assessment_progress
from app.services.assessment_service import AssessmentService
from app.services.llm_service import LLMService
from app.utils.session_store import get_session_assessments, save_assessment

router = APIRouter(prefix="/api/assessments", tags=["Student Assessments"])
SUPPORTED_SUBJECTS = {"history", "geography", "economics", "islamiat", "physics", "math"}


def get_assessment_service(
    llm_service: LLMService = Depends(get_llm_service),
) -> AssessmentService:
    return AssessmentService(llm_service)


@router.post("/evaluate", response_model=AssessmentEvaluation)
async def evaluate_student_answer(
    request: AssessmentRequest,
    x_session_id: str = Header(..., alias="X-Session-ID"),
    service: AssessmentService = Depends(get_assessment_service),
):
    """Evaluate and save an answer only after the student explicitly opts in."""
    if not request.question_text.strip() or not request.answer_text.strip():
        raise HTTPException(status_code=422, detail="Question and student answer must contain text.")

    try:
        result = service.evaluate(request)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail=f"Could not validate assessment output: {exc}") from exc

    try:
        saved = save_assessment(x_session_id, result)
        return AssessmentEvaluation(**saved)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail="Assessment was generated but could not be saved.") from exc


@router.get("/history", response_model=AssessmentHistoryResponse)
async def assessment_history(
    x_session_id: str = Header(..., alias="X-Session-ID"),
    subject: Optional[str] = Query(default=None),
):
    """Return this browser session's saved assessments, optionally by subject."""
    if subject and subject not in SUPPORTED_SUBJECTS:
        raise HTTPException(status_code=422, detail="Unsupported subject filter.")
    records = get_session_assessments(x_session_id)
    if subject:
        records = [record for record in records if record.get("subject") == subject]
    return {"assessments": records}


@router.get("/progress", response_model=AssessmentProgressResponse)
async def assessment_progress(
    x_session_id: str = Header(..., alias="X-Session-ID"),
    subject: Optional[str] = Query(default=None),
):
    """Return subject or all-subject progress from saved student assessments."""
    if subject and subject not in SUPPORTED_SUBJECTS:
        raise HTTPException(status_code=422, detail="Unsupported subject filter.")
    records = get_session_assessments(x_session_id)
    return build_assessment_progress(records, subject=subject)
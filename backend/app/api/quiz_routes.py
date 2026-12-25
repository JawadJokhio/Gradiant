"""AI quiz-generation endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from app.core.caie_syllabus import OutOfSyllabusError
from app.core.dependencies import get_data_repository, get_llm_service
from app.models.schemas import QuizGenerationRequest, QuizGenerationResponse
from app.repositories.data_repository import DataRepository
from app.services.llm_service import LLMService
from app.services.quiz_service import QuizService

router = APIRouter(prefix="/api/quiz", tags=["AI Quiz"])


def get_quiz_service(
    llm_service: LLMService = Depends(get_llm_service),
    data_repository: DataRepository = Depends(get_data_repository),
) -> QuizService:
    return QuizService(llm_service, data_repository=data_repository)


@router.post("/generate", response_model=QuizGenerationResponse)
async def generate_quiz(
    request: QuizGenerationRequest,
    service: QuizService = Depends(get_quiz_service),
):
    try:
        return service.generate(request)
    except OutOfSyllabusError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail=f"Could not validate generated quiz: {exc}") from exc

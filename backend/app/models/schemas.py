from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import List, Literal, Optional

# ─── Existing Schemas ─────────────────────────────────────────────────────────

class WeaknessAnalysisResponse(BaseModel):
    weak_areas: List[str]
    improvement_plan: str
    summary: str

class PaperSession(BaseModel):
    session_name: str
    papers: List[str]

class YearlyPapers(BaseModel):
    year: str
    sessions: List[PaperSession]

class AIAnswerResponse(BaseModel):
    answer: str
    marks: int

class MapAnalysisResponse(BaseModel):
    features: list
    explanation: str
    query: str

# ─── OCR Schemas ─────────────────────────────────────────────────────────────

class TextBlock(BaseModel):
    text: str
    confidence: float
    bbox: Optional[list] = None   # Bounding box [x1, y1, x2, y2]

class OCRResult(BaseModel):
    raw_text: str
    confidence: float             # Average confidence across all blocks
    blocks: List[TextBlock]
    language_detected: str        # "en" | "ur" | "mixed"
    processing_time_ms: float

# ─── Student Answer Assessment ───────────────────────────────────────────────

class AssessmentRequest(BaseModel):
    subject: Literal["history", "geography", "economics", "islamiat", "physics", "math"]
    question_text: str = Field(min_length=3, max_length=12000)
    answer_text: str = Field(min_length=1, max_length=20000)
    marks_available: int = Field(ge=1, le=100)
    marking_criteria: Optional[str] = Field(default=None, max_length=12000)
    topic_tag: Optional[str] = Field(default=None, max_length=100)


class AssessmentCriterion(BaseModel):
    criterion: str = Field(min_length=1, max_length=200)
    marks_awarded: int = Field(ge=0)
    marks_available: int = Field(ge=0)
    evidence: str = Field(max_length=3000)
    feedback: str = Field(max_length=3000)


class AssessmentEvaluation(BaseModel):
    assessment_id: str
    subject: str
    question_text: str
    answer_text: str
    topic_tag: Optional[str] = None
    rubric_id: Optional[str] = None
    marking_criteria: Optional[str] = None
    marks_awarded: int = Field(ge=0, le=100)
    marks_available: int = Field(ge=1, le=100)
    criteria: List[AssessmentCriterion]
    strengths: List[str]
    improvements: List[str]
    overall_feedback: str = Field(max_length=3000)
    confidence: Literal["low", "medium", "high"]
    marking_basis: Literal["provided_criteria", "indicative_estimate"]
    provisional: bool
    created_at: str


class AssessmentHistoryResponse(BaseModel):
    assessments: List[AssessmentEvaluation]


class SkillProgress(BaseModel):
    subject: str
    topic_tag: Optional[str] = None
    criterion: str
    attempts: int
    marks_awarded: int
    marks_available: int
    attainment_percent: float
    status: Literal["insufficient_evidence", "practice_priority", "developing", "on_track"]
    trend_change_percentage_points: Optional[float] = None
    last_attempted: Optional[str] = None
    latest_evidence: Optional[str] = None
    latest_feedback: Optional[str] = None


class SubjectProgressSummary(BaseModel):
    subject: str
    total_assessments: int
    criteria_based_assessments: int
    diagnostic_assessments: int
    low_confidence_assessments: int
    indicative_assessments: int
    criteria_marks_awarded: int
    criteria_marks_available: int
    criteria_score_percent: Optional[float] = None
    practice_priority_count: int


class AssessmentProgressResponse(BaseModel):
    subject: Optional[str] = None
    total_assessments: int
    criteria_based_assessments: int
    diagnostic_assessments: int
    low_confidence_assessments: int
    indicative_assessments: int
    subject_summaries: List[SubjectProgressSummary]
    practice_priorities: List[SkillProgress]
    skill_progress: List[SkillProgress]

# ─── AI-Generated Quiz ────────────────────────────────────────────────────────

class QuizGenerationRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=100)
    topic: Optional[str] = Field(default=None, min_length=1, max_length=160)
    question_count: int = Field(default=5, ge=1, le=20)
    difficulty: Literal["easy", "medium", "hard"] = "medium"

    @field_validator("subject", mode="before")
    @classmethod
    def validate_quiz_subject(cls, value):
        from app.core.caie_syllabus import resolve_syllabus
        if not isinstance(value, str) or not value.strip():
            raise ValueError("A supported CAIE O-Level subject is required.")
        spec = resolve_syllabus(value)
        return spec.key

    @field_validator("topic", mode="before")
    @classmethod
    def normalize_quiz_topic(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return None
        return value


class GeneratedQuizOption(BaseModel):
    key: Literal["A", "B", "C", "D"]
    text: str = Field(min_length=1, max_length=500)


class GeneratedQuizQuestion(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    prompt: str = Field(min_length=1, max_length=2000)
    options: List[GeneratedQuizOption] = Field(min_length=4, max_length=4)
    correct_option: Literal["A", "B", "C", "D"] = Field(alias="correctOption")
    marks: float = Field(default=1, gt=0, le=1000)
    syllabus_topic: Optional[str] = Field(default=None, alias="syllabusTopic", max_length=200)


class QuizGenerationResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    syllabus_code: Optional[str] = Field(default=None, alias="syllabusCode")
    syllabus_title: Optional[str] = Field(default=None, alias="syllabusTitle")
    questions: List[GeneratedQuizQuestion]

# ─── Weakness Tracking Schemas ────────────────────────────────────────────────

class WeakArea(BaseModel):
    topic: str
    subject: str
    weakness_score: float         # 0.0 – 1.0
    attempts: int
    last_attempted: Optional[str] = None
    display_name: str

class PracticeQuestion(BaseModel):
    question_id: str
    subject: str
    topic: str
    question_text: str
    marks: int
    year: Optional[str] = None
    difficulty: str               # "easy" | "medium" | "hard"
    why_recommended: str

class EnhancedWeaknessResponse(BaseModel):
    weak_areas: List[WeakArea]
    practice_questions: List[PracticeQuestion]
    improvement_plan: str
    summary: str
    overall_readiness_score: float
    study_session_suggestion: str
    total_interactions: int

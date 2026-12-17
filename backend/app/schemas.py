from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


TrackType = Literal["academic", "aptitude", "reasoning", "verbal", "coding"]
DifficultyType = Literal["Easy", "Medium", "Hard"]
RoleType = Literal["faculty", "student"]
QuestionStatusType = Literal["draft", "approved", "rejected", "published"]


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    role: RoleType = "student"
    roll_no: Optional[str] = None
    department: str = "CSE (AI & ML)"


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    roll_no: Optional[str] = None
    role: str
    department: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Ingestion & Strict LLM MCQ Schema ----------
class GeneratedMCQSchema(BaseModel):
    """Strict structured JSON schema enforced on LLM and fallback outputs."""
    question: str = Field(..., min_length=10)
    options: List[str] = Field(..., min_length=4, max_length=4)
    correct_option: int = Field(..., ge=0, le=3)
    explanation: str = Field(..., min_length=8)
    difficulty: DifficultyType
    concept: str = Field(..., min_length=2, max_length=120)
    track: TrackType

    @field_validator("options")
    @classmethod
    def validate_four_nonempty_options(cls, value: List[str]) -> List[str]:
        cleaned = [opt.strip() for opt in value if opt and opt.strip()]
        if len(cleaned) != 4:
            raise ValueError("Exactly 4 non-empty options are required")
        return cleaned


class MaterialIngestOut(BaseModel):
    id: int
    title: str
    track: str
    subject: str
    source_type: str
    raw_filename: Optional[str] = None
    extracted_text: str
    chunks: List[str]
    extraction_method: str
    created_at: datetime


class GenerateQuestionsRequest(BaseModel):
    material_id: Optional[int] = None
    topic: Optional[str] = None
    raw_text: Optional[str] = None
    title: Optional[str] = None
    track: TrackType = "academic"
    subject: str = "Machine Learning"
    num_questions: int = Field(default=6, ge=1, le=20)
    easy_count: int = Field(default=2, ge=0, le=20)
    medium_count: int = Field(default=2, ge=0, le=20)
    hard_count: int = Field(default=2, ge=0, le=20)


class QuestionOut(BaseModel):
    id: int
    material_id: Optional[int] = None
    quiz_id: Optional[int] = None
    question_text: str
    options: List[str]
    correct_option: int
    explanation: str
    difficulty: str
    concept: str
    track: str
    subject: str
    status: str
    created_at: datetime


class QuestionUpdateRequest(BaseModel):
    question_text: Optional[str] = None
    options: Optional[List[str]] = None
    correct_option: Optional[int] = Field(default=None, ge=0, le=3)
    explanation: Optional[str] = None
    difficulty: Optional[DifficultyType] = None
    concept: Optional[str] = None


class QuestionDecisionRequest(BaseModel):
    decision: Literal["approve", "reject", "publish", "draft"]


class CreateQuizRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = ""
    track: TrackType = "academic"
    subject: str = "General"
    duration_seconds: int = Field(default=300, ge=30, le=7200)
    question_ids: List[int] = Field(..., min_length=1)
    publish_immediately: bool = True


class QuizSummaryOut(BaseModel):
    id: int
    title: str
    description: str
    track: str
    subject: str
    quiz_type: str
    duration_seconds: int
    status: str
    question_count: int
    attempt_count: int = 0
    created_at: datetime


# ---------- Assessment Engine ----------
class StudentQuestionOut(BaseModel):
    """Question payload sent during an active quiz (excludes answer & explanation)."""
    id: int
    question_text: str
    options: List[str]
    difficulty: str
    concept: str
    track: str
    subject: str


class StartAttemptResponse(BaseModel):
    attempt_id: int
    quiz_id: int
    quiz_title: str
    track: str
    subject: str
    attempt_mode: str
    duration_seconds: int
    started_at: datetime
    expires_at: datetime
    remaining_seconds: int
    questions: List[StudentQuestionOut]


class AnswerSubmissionItem(BaseModel):
    question_id: int
    selected_option: Optional[int] = Field(default=None, ge=0, le=3)


class SubmitAttemptRequest(BaseModel):
    answers: List[AnswerSubmissionItem]
    auto_submitted: bool = False


class QuestionReviewOut(BaseModel):
    question_id: int
    question_text: str
    options: List[str]
    selected_option: Optional[int] = None
    correct_option: int
    is_correct: bool
    explanation: str
    difficulty: str
    concept: str


class ConceptBreakdownItem(BaseModel):
    concept: str
    total: int
    correct: int
    accuracy_pct: float
    is_weak: bool


class DifficultyBreakdownItem(BaseModel):
    difficulty: str
    total: int
    correct: int
    accuracy_pct: float


class AttemptResultOut(BaseModel):
    attempt_id: int
    quiz_id: int
    quiz_title: str
    track: str
    subject: str
    attempt_mode: str
    status: str
    auto_submitted: bool
    score: float
    max_score: float
    accuracy_pct: float
    correct_count: int
    total_questions: int
    time_taken_seconds: int
    rank: Optional[int] = None
    total_participants: int = 0
    submitted_at: Optional[datetime] = None
    concept_breakdown: List[ConceptBreakdownItem]
    difficulty_breakdown: List[DifficultyBreakdownItem]
    weak_concepts_detected: List[str]
    question_reviews: List[QuestionReviewOut]


class LeaderboardEntryOut(BaseModel):
    rank: int
    student_id: int
    student_name: str
    roll_no: Optional[str] = None
    accuracy_pct: float
    score: float
    max_score: float
    time_taken_seconds: int
    attempts_count: int = 1


class TargetedPracticeRequest(BaseModel):
    concepts: Optional[List[str]] = None
    track: Optional[TrackType] = None
    num_questions: int = Field(default=5, ge=2, le=15)
    mode: Literal["practice", "reassessment"] = "practice"
    parent_quiz_id: Optional[int] = None

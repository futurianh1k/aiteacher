from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    display_name: str
    role: str = Field(pattern="^(student|instructor|admin)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: str

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    token: str
    user: UserOut


# ---------- Project ----------
class ProjectCreate(BaseModel):
    course_name: str
    lesson_name: str
    ncs_code: str | None = None


class ProjectOut(BaseModel):
    id: str
    course_name: str
    lesson_name: str
    ncs_code: str | None
    owner_id: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Material / Job ----------
class MaterialOut(BaseModel):
    id: str
    project_id: str
    file_name: str
    status: str
    error: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class JobStatusOut(BaseModel):
    id: str
    run_type: str
    state: str
    progress: int
    current_step: str | None
    result: dict | None
    error: str | None
    retryable: bool
    created_at: datetime
    completed_at: datetime | None

    class Config:
        from_attributes = True


# ---------- RAG ----------
class RagSearchRequest(BaseModel):
    project_id: str
    lesson: str | None = None
    ncs_code: str | None = None
    query: str
    top_k: int = 5


class ChunkHit(BaseModel):
    chunk_id: str
    text: str
    score: float
    file_name: str
    page: int | None


class RagSearchResponse(BaseModel):
    chunks: list[ChunkHit]
    citations: list[ChunkHit]
    evidence_sufficient: bool


# ---------- Question generation ----------
class QuestionTypeCounts(BaseModel):
    multiple_choice: int = 0
    short_answer: int = 0
    practice: int = 0


class QuestionGenerateRequest(BaseModel):
    project_id: str
    question_types: QuestionTypeCounts
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    topic_query: str | None = None
    include_citation: bool = True


class CitationOut(BaseModel):
    chunk_id: str
    excerpt: str
    score: float
    file_name: str | None
    page: int | None

    class Config:
        from_attributes = True


class VerificationOut(BaseModel):
    id: str
    passed: bool
    score: float
    checks: dict
    issues: list | None
    created_at: datetime

    class Config:
        from_attributes = True


class QuestionOut(BaseModel):
    id: str
    project_id: str
    type: str
    difficulty: str
    concept: str
    body: str
    options: list | None
    answer: str
    accepted_answers: list | None
    explanation: str
    scenario: dict | None
    points: int
    validation_status: str
    approval_status: str
    version_no: int
    citations: list[CitationOut] = []
    verifications: list[VerificationOut] = []
    created_at: datetime

    class Config:
        from_attributes = True


class QuestionGenerateResponse(BaseModel):
    run_id: str
    questions: list[QuestionOut]


class QuestionPatch(BaseModel):
    body: str | None = None
    answer: str | None = None
    options: list | None = None
    accepted_answers: list | None = None
    explanation: str | None = None
    difficulty: str | None = None
    approval: str | None = Field(default=None, pattern="^(approved|pending)$")


# ---------- Practice scenario / Evaluation set ----------
class PracticeScenarioGenerateRequest(BaseModel):
    project_id: str
    scope: str
    goal: str
    environment: str = "Python 3.11 로컬 환경"
    difficulty: str = "medium"


class EvaluationSetGenerateRequest(BaseModel):
    project_id: str
    purpose: str
    ratios: QuestionTypeCounts
    total_points: int = 100
    difficulty_distribution: dict[str, int] = Field(default_factory=lambda: {"easy": 30, "medium": 50, "hard": 20})


class EvaluationSetOut(BaseModel):
    id: str
    project_id: str
    purpose: str
    question_ids: list[str]
    total_points: int
    distribution: dict
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Export ----------
class ExportRequest(BaseModel):
    project_id: str
    question_ids: list[str]
    variant: str = Field(default="student", pattern="^(student|instructor)$")
    include_citation: bool = True
    shuffle: bool = False


class ExportOut(BaseModel):
    id: str
    file_name: str
    variant: str
    download_url: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Student / Answer ----------
class StudentEnrollRequest(BaseModel):
    project_id: str


class StudentOut(BaseModel):
    id: str
    user_id: str
    project_id: str
    display_name: str | None

    class Config:
        from_attributes = True


class AnswerSubmitRequest(BaseModel):
    question_id: str
    answer: str
    response_time: int | None = None


class AnswerResultOut(BaseModel):
    id: str
    question_id: str
    answer: str
    is_correct: bool | None
    score: float | None
    method: str
    confidence: float
    needs_review: bool
    grading_evidence: str | None
    submitted_at: datetime

    class Config:
        from_attributes = True


class HistoryItemOut(BaseModel):
    concept: str
    attempts: int
    correct: int
    correct_rate: float
    review_count: int
    recommend_level: str
    last_studied_at: datetime
    next_action: str | None

    class Config:
        from_attributes = True


# ---------- Error / Coaching / Adaptive ----------
class ErrorPatternOut(BaseModel):
    id: str
    concept: str
    error_type: str
    reason: str
    evidence: str | None
    confidence: float
    repeat_count: int
    status: str

    class Config:
        from_attributes = True


class FeedbackOut(BaseModel):
    id: str
    why_wrong: str
    concept_explanation: str
    review_steps: list
    grounded: bool
    citations: list[CitationOut] = []
    created_at: datetime

    class Config:
        from_attributes = True


class RecommendationRequest(BaseModel):
    project_id: str
    concept: str | None = None


class RecommendationOut(BaseModel):
    id: str
    concept: str
    difficulty: str
    reason: str
    questions: list[QuestionOut] = []
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Admin ----------
class AgentRunOut(BaseModel):
    id: str
    project_id: str | None
    run_type: str
    state: str
    model: str
    progress: int
    current_step: str | None
    error: str | None
    retryable: bool
    created_at: datetime
    completed_at: datetime | None

    class Config:
        from_attributes = True


class RetryRequest(BaseModel):
    reason: str | None = None

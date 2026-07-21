import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """PRD F-13 인증/권한: 이메일 기반 계정 + RBAC (student/instructor/admin)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))  # student | instructor | admin
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Project(Base):
    """PRD 27장 ERD: 과정/차시/NCS 기반 교육과정 작업 단위."""

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    course_name: Mapped[str] = mapped_column(String(255))
    lesson_name: Mapped[str] = mapped_column(String(255))
    ncs_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(30), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    materials: Mapped[list["Material"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    questions: Mapped[list["Question"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Material(Base):
    """PRD F-02, 27장: 원본 교재/강의자료 메타데이터."""

    __tablename__ = "materials"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    storage_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="uploaded")  # uploaded|processing|active|failed
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="materials")
    chunks: Mapped[list["MaterialChunk"]] = relationship(back_populates="material", cascade="all, delete-orphan")


class MaterialChunk(Base):
    """PRD 19장/27장: RAG 검색 단위 (Chunking + Embedding)."""

    __tablename__ = "material_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    material_id: Mapped[str] = mapped_column(String(36), ForeignKey("materials.id"))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    block_type: Mapped[str] = mapped_column(String(30), default="paragraph")  # paragraph|code|heading|table
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|review_needed
    chunk_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    material: Mapped["Material"] = relationship(back_populates="chunks")


class PromptVersion(Base):
    """PRD F-14, 27장: Agent별 Prompt 템플릿 버전(재현성/감사)."""

    __tablename__ = "prompt_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    agent_type: Mapped[str] = mapped_column(String(50))
    version: Mapped[str] = mapped_column(String(20))
    template: Mapped[str] = mapped_column(Text)
    schema_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AgentRun(Base):
    """PRD F-14, API-18/19, 27장: 모든 Agent 실행 추적 (관측/재시도)."""

    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id"), nullable=True)
    run_type: Mapped[str] = mapped_column(String(50))  # document_processing|question_generation|verification|...
    target_id: Mapped[str | None] = mapped_column(String(36), nullable=True)  # 재시도 대상 리소스 (예: material_id)
    state: Mapped[str] = mapped_column(String(20), default="pending")  # pending|running|succeeded|failed
    input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model: Mapped[str] = mapped_column(String(50), default="heuristic")
    prompt_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str | None] = mapped_column(String(80), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    retryable: Mapped[bool] = mapped_column(Boolean, default=True)
    retry_of: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Question(Base):
    """PRD 18장/27장: 문제(객관식/단답형/실습형) 및 평가 문항."""

    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    material_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    type: Mapped[str] = mapped_column(String(20))  # multiple_choice|short_answer|practice
    difficulty: Mapped[str] = mapped_column(String(20), default="medium")  # easy|medium|hard
    concept: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    options: Mapped[list | None] = mapped_column(JSON, nullable=True)  # multiple_choice
    answer: Mapped[str] = mapped_column(Text)
    accepted_answers: Mapped[list | None] = mapped_column(JSON, nullable=True)  # short_answer 동의 표현
    explanation: Mapped[str] = mapped_column(Text, default="")
    scenario: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # practice: background/procedure/deliverables/rubric
    points: Mapped[int] = mapped_column(Integer, default=10)
    validation_status: Mapped[str] = mapped_column(String(20), default="draft")  # draft|passed|failed|approved
    approval_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved
    approved_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    prompt_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_eval_only: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    project: Mapped["Project"] = relationship(back_populates="questions")
    citations: Mapped[list["Citation"]] = relationship(back_populates="question", cascade="all, delete-orphan")
    verifications: Mapped[list["VerificationResult"]] = relationship(back_populates="question", cascade="all, delete-orphan")


class Citation(Base):
    """PRD F-07, 27장: 결과-근거 연결 (Citation)."""

    __tablename__ = "citations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    target_type: Mapped[str] = mapped_column(String(20))  # question|feedback
    target_id: Mapped[str] = mapped_column(String(36), index=True)
    question_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("questions.id"), nullable=True)
    chunk_id: Mapped[str] = mapped_column(String(36), ForeignKey("material_chunks.id"))
    excerpt: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)

    question: Mapped["Question"] = relationship(back_populates="citations")


class VerificationResult(Base):
    """PRD F-08, 13장: Verification Agent 결과 (근거/난이도/중복/정답/실행가능성)."""

    __tablename__ = "verification_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    question_id: Mapped[str] = mapped_column(String(36), ForeignKey("questions.id"))
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    checks: Mapped[dict] = mapped_column(JSON)  # {citation: bool, answer_count: bool, duplicate: bool, runnable: bool}
    issues: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    question: Mapped["Question"] = relationship(back_populates="verifications")


class QuestionVersion(Base):
    """PRD F-15: 문제 편집/승인 시 이전 버전 스냅샷 (재현성/충돌 방지 감사 로그)."""

    __tablename__ = "question_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    question_id: Mapped[str] = mapped_column(String(36), ForeignKey("questions.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON)
    edited_by: Mapped[str] = mapped_column(String(36))
    approval_status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class DocumentExport(Base):
    """PRD F-09, 30장: DOCX 문제집 내보내기 이력."""

    __tablename__ = "document_exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    storage_uri: Mapped[str] = mapped_column(String(500))
    variant: Mapped[str] = mapped_column(String(20))  # student|instructor
    question_ids: Mapped[list] = mapped_column(JSON)
    options: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class EvaluationSet(Base):
    """PRD F-06: 차시별 평가 세트 (유형 비율/배점/난이도 분포)."""

    __tablename__ = "evaluation_sets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"))
    purpose: Mapped[str] = mapped_column(String(200), default="")
    question_ids: Mapped[list] = mapped_column(JSON)
    total_points: Mapped[int] = mapped_column(Integer, default=0)
    distribution: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Student(Base):
    """PRD 27장: 학생 최소 식별 정보 (user와 분리)."""

    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id"), index=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StudentAnswer(Base):
    """PRD F-10, 27장: 학생의 모든 풀이 시도 (StudentAnswer)."""

    __tablename__ = "student_answers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("students.id"), index=True)
    question_id: Mapped[str] = mapped_column(String(36), ForeignKey("questions.id"), index=True)
    answer: Mapped[str] = mapped_column(Text)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    attempt_no: Mapped[int] = mapped_column(Integer, default=1)
    response_time: Mapped[int | None] = mapped_column(Integer, nullable=True)  # seconds
    method: Mapped[str] = mapped_column(String(20), default="rule")  # rule|llm_assisted|manual_review
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    grading_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ErrorPattern(Base):
    """PRD F-11, 27장: 오답 원인/취약 개념 분석."""

    __tablename__ = "error_patterns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("students.id"), index=True)
    question_id: Mapped[str] = mapped_column(String(36), ForeignKey("questions.id"))
    answer_id: Mapped[str] = mapped_column(String(36), ForeignKey("student_answers.id"))
    concept: Mapped[str] = mapped_column(String(200))
    error_type: Mapped[str] = mapped_column(String(50))  # concept_misunderstanding|careless|range_error|syntax|unknown
    reason: Mapped[str] = mapped_column(Text)  # 확인 사실 기반 설명
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.6)
    repeat_count: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open|reviewed|resolved
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Feedback(Base):
    """PRD F-11/코칭, 13장 Coaching Agent 출력: 근거 기반 코칭 설명."""

    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    answer_id: Mapped[str] = mapped_column(String(36), ForeignKey("student_answers.id"))
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("students.id"), index=True)
    error_pattern_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    why_wrong: Mapped[str] = mapped_column(Text)  # 확인된 사실
    concept_explanation: Mapped[str] = mapped_column(Text)  # 교재 근거 기반 설명 (AI 추론, citation 필수)
    review_steps: Mapped[list] = mapped_column(JSON)
    grounded: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LearningHistory(Base):
    """PRD F-12, 27장: 개념별 학습 이력 집계 (Adaptive 추천 기반)."""

    __tablename__ = "learning_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("students.id"), index=True)
    concept: Mapped[str] = mapped_column(String(200))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    correct_rate: Mapped[float] = mapped_column(Float, default=0.0)
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    recommend_level: Mapped[str] = mapped_column(String(20), default="maintain")  # reinforce|maintain|advance
    last_studied_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    next_action: Mapped[str | None] = mapped_column(String(200), nullable=True)


class Recommendation(Base):
    """PRD F-12, 13장 Adaptive Question Agent 출력."""

    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("students.id"), index=True)
    concept: Mapped[str] = mapped_column(String(200))
    question_ids: Mapped[list] = mapped_column(JSON)
    difficulty: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

# 교재 기반 개인 맞춤형 문제 생성 및 오답 코칭 AI Agent

첨부된 PRD(`교재 기반 개인 맞춤형 문제 생성 및 오답 코칭 AI Agent | PRD`, v1.0)를 기반으로 구현한
Agentic AI 학습 지원 시스템의 동작하는 MVP 웹서비스입니다. Python 교재/강의 자료를 업로드하면
근거 기반으로 문제를 생성·검증하고, 학생 풀이 결과를 채점·분석하여 개인 맞춤형 코칭과 복습 문제를
추천하는 전체 흐름(Phase 1~3)이 실제로 동작합니다.

## 핵심 원칙 (PRD 5장 그대로 구현)

- **교재 근거 100%** — 모든 문제/코칭은 업로드된 교재 Chunk에서 발췌하거나(개념 설명), 실제로
  코드를 실행한 결과(코드 문제)를 사용합니다. 근거 없는 문제는 애초에 생성되지 않습니다.
- **검증 전 배포 금지** — Verification Agent를 통과(`validation_status=passed`)하고 강사가
  승인(`approval_status=approved`)한 문제만 학생에게 노출되거나 DOCX로 출력됩니다.
- **결정론적 채점 우선** — 객관식/단답형은 규칙 엔진으로 확정 채점하고, 실습형은 자동 확정하지
  않고 강사의 보조 평가 대상으로 남깁니다 (A-07).
- **확인 사실과 AI 추론의 분리** — 오답 분석(Error Analysis Agent)은 채점 결과 비교라는 "확인된
  사실"만 다루고, 개념 설명(Coaching Agent)은 근거가 있을 때만 "AI 추론"을 제공합니다.

## 아키텍처와 PRD 대비 구현 결정

공식 기술 스택(React, FastAPI, LangGraph, PostgreSQL/pgvector, Qwen3)을 최대한 따르되, 별도
인프라(GPU 모델 서빙, Postgres 서버) 없이도 즉시 실행 가능하도록 아래와 같이 구성했습니다.

| 영역 | PRD 명시 스택 | 이 구현 | 비고 |
|---|---|---|---|
| Backend | FastAPI | **FastAPI** | 동일 |
| Frontend | React | **React (Vite)** | 동일 |
| Agent 오케스트레이션 | LangGraph | **LangGraph** | 문제 생성→검증→(미통과 시)재생성 파이프라인을 실제 `StateGraph`로 구현 (`backend/app/agents/pipeline.py`) |
| DB | PostgreSQL + pgvector | **SQLite** (기본) | `DATABASE_URL` 환경변수로 Postgres 전환 가능하도록 SQLAlchemy로 설계. pgvector의 HNSW 인덱스는 프로덕션 전환 시 적용 권장 |
| 임베딩 | Qwen3-Embedding-8B | **HashingVectorizer 기반 결정론적 임베딩** | `backend/app/services/embeddings.py` 하나의 모듈만 교체하면 실제 임베딩 모델로 전환 가능 |
| 문제 생성 LLM | Qwen3-32B | **규칙 기반 생성기 + 코드 샌드박스 실행** | 아래 "문제 생성 방식" 참고 |
| 검증 샌드박스 | 규칙+LLM+샌드박스 | **규칙 + Python 서브프로세스 샌드박스** | `backend/app/services/code_sandbox.py` |

### 문제 생성 방식에 대한 설계 결정

이 환경에는 Qwen3-32B 같은 LLM 서빙 인프라가 없습니다. 대신 `LLM_PROVIDER=heuristic`(기본값)
결정론적 생성기를 사용합니다:

- **코드 기반 문제**: 교재의 코드 블록을 실제로 격리된 서브프로세스에서 실행하여 진짜 출력 결과를
  정답으로 사용합니다("다음 코드의 출력 결과는?"). 오답 선택지는 정답을 규칙적으로 변형해 생성합니다.
- **개념 기반 문제**: 교재 문단에서 발췌한 문장을 정답으로, 다른 개념 문단에서 발췌한 문장을
  오답 선택지로 사용합니다.
- **실습형 문제**: 배경/목표/요구사항/절차/제출물/평가기준을 교재 근거로부터 구조화하여 생성합니다.

이 방식은 "교재 근거 100%"와 "검증 가능한 정답"을 코드 차원에서 강제한다는 장점이 있습니다.
`Question Generator Agent` 노드(`agents/pipeline.py`, `services/generation.py`)만 교체하면
실제 Qwen3/OpenAI 호환 LLM 호출로 전환할 수 있도록 RAG 검색 → 생성 → 검증 → 저장 파이프라인이
분리되어 있습니다.

### 그 외 단순화한 부분

- PRD의 `프로젝트 > 과정 > 차시 > NCS 능력단위` 4단계 계층을 `Project(course_name, lesson_name,
  ncs_code)` 한 테이블로 단순화했습니다 (한 Project = 한 차시 작업 단위).
- 비동기 작업(F-02 문서 처리)은 FastAPI `BackgroundTasks` + `AgentRun` 상태 폴링으로 구현했습니다
  (Celery/Redis 같은 별도 큐 없이 동일한 API 계약 `GET /jobs/{id}` 제공).
- `QuestionVersion`으로 편집 이력 스냅샷은 남기지만, 동시 편집 충돌 잠금(F-15의 "충돌 방지")은
  구현하지 않았습니다.
- SSO(A-03), 다중 테넌트 운영(A-02)은 Future Roadmap 범위로 제외했습니다.

## 기능 구현 현황 (PRD 17장 기능 요구사항 F-01~F-15)

| ID | 기능 | 구현 위치 |
|---|---|---|
| F-01 | 프로젝트 생성 | `routers/projects.py` |
| F-02 | 교재 업로드/처리 | `routers/materials.py`, `services/document_processing.py`, `services/document_worker.py` |
| F-03 | 근거 검색(RAG) | `routers/rag.py`, `services/rag.py` |
| F-04 | 문제 생성 | `routers/questions.py`, `agents/pipeline.py` |
| F-05 | 실습 시나리오 생성 | `POST /practice-scenarios/generate` |
| F-06 | 평가 문항 생성 | `POST /evaluation-sets/generate` |
| F-07 | 근거 출처 표시 | `Citation` 모델 전체 결과에 연결 |
| F-08 | Verification Agent | `services/verification.py` |
| F-09 | DOCX 다운로드 | `services/docx_export.py`, `routers/exports.py` |
| F-10 | 학생 풀이 저장/채점 | `routers/students.py`, `services/grading.py` |
| F-11 | 오답 분석 | `services/error_analysis.py` |
| F-12 | 유사 문제 생성/추천 | `services/adaptive.py` |
| F-13 | 인증/권한(RBAC) | `core/security.py`, `core/deps.py` |
| F-14 | 생성 이력/버전(AgentRun) | `services/agent_run.py`, `GET /admin/agent-runs` |
| F-15 | 문제 편집/승인 | `PATCH /questions/{id}`, `QuestionVersion` |

## 실행 방법

### 1. 백엔드

```bash
cd backend
pip install -r requirements.txt
python -m scripts.seed        # 데모 계정 + 샘플 Python 교재 + 문제 자동 생성
uvicorn app.main:app --reload --port 8000
```

기본값은 `backend/data/app.db` (SQLite)를 사용합니다. Postgres로 전환하려면:

```bash
export DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/aiteacher"
```

### 2. 프론트엔드

```bash
cd frontend
npm install
npm run dev       # http://localhost:5173, /api 요청은 8000번 백엔드로 프록시됨
```

### 3. 데모 계정 (seed 스크립트 실행 후)

| 역할 | 이메일 | 비밀번호 |
|---|---|---|
| 강사 | instructor@demo.com | instructor123 |
| 학생 | student@demo.com | student123 |
| 관리자 | admin@demo.com | admin123 |

로그인 화면에서 데모 계정 버튼을 눌러 바로 체험할 수 있습니다.

## 전체 흐름 데모 시나리오

1. **강사**로 로그인 → 프로젝트(과정/차시/NCS) 생성 → PDF/DOCX 교재 업로드 (처리 상태 실시간 폴링)
2. "문제 생성/검증" 탭에서 유형별 수량과 난이도를 지정해 문제 생성 → RAG 검색 → LangGraph 파이프라인이
   생성/검증을 자동 수행 → 검증 통과한 문제를 승인
3. "DOCX 다운로드" 탭에서 승인된 문제를 선택해 학생용/강사용 문제집 생성
4. **학생**으로 로그인 → 문제 풀이 → 자동 채점 → 오답 시 근거 기반 코칭 확인
5. "학습 이력" 탭에서 개념별 정답률/권장 수준 확인, "맞춤 추천" 탭에서 적응형 추천 문제 확인
6. **관리자**로 로그인 → AgentRun 이력 조회, 실패한 문서 처리 작업 재시도 (UC-07)

## 저장소 구조

```
backend/
  app/
    core/       # 설정, DB 세션, 인증/보안, 권한 의존성
    models/     # SQLAlchemy 모델 (PRD 27장 ERD 매핑)
    schemas/    # Pydantic 요청/응답 스키마
    services/   # Agent별 핵심 로직 (RAG, 생성, 검증, 채점, 오답분석, 코칭, 추천, DOCX)
    agents/     # LangGraph 파이프라인
    routers/    # PRD 28장 API 설계 매핑
  scripts/seed.py
frontend/
  src/
    pages/{instructor,student,admin}/
    components/
    api/, context/
```

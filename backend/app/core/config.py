import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = DATA_DIR / "storage"
EXPORT_DIR = DATA_DIR / "exports"

DATA_DIR.mkdir(parents=True, exist_ok=True)
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


class Settings:
    # PRD 27장: 공식 스택은 PostgreSQL+pgvector. 별도 인프라 없이 바로 구동 가능하도록
    # 기본값은 SQLite를 사용하고, DATABASE_URL 환경변수로 Postgres 전환을 지원한다.
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'app.db'}")
    jwt_secret: str = os.getenv("JWT_SECRET", "dev-secret-change-in-production")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))

    # PRD A-05: Qwen3-32B는 API 또는 자체 서빙 중 선택. 이 MVP는 별도 모델 서빙 없이도
    # 항상 동작해야 하므로 결정론적 규칙 기반 생성기(app/services/generation.py)를 사용한다.
    # Question Generator Agent는 agents/pipeline.py 의 LangGraph 노드로 분리되어 있어,
    # 실제 Qwen3/OpenAI 호환 LLM 호출로 교체해도 RAG/검증/저장 파이프라인은 변경이 필요 없다.
    llm_provider: str = os.getenv("LLM_PROVIDER", "heuristic")

    rag_evidence_threshold: float = float(os.getenv("RAG_EVIDENCE_THRESHOLD", "0.12"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "25"))


settings = Settings()

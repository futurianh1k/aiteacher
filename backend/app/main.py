from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import Base, engine
from app.routers import admin, auth, exports, materials, projects, questions, rag, students

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="교재 기반 개인 맞춤형 문제 생성 및 오답 코칭 AI Agent",
    description="PRD 기반 Agentic AI 학습 지원 시스템 MVP",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(materials.router)
api_router.include_router(rag.router)
api_router.include_router(questions.router)
api_router.include_router(exports.router)
api_router.include_router(students.router)
api_router.include_router(admin.router)

app.include_router(api_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}

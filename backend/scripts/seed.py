"""데모 데이터 시드 스크립트.

계정(강사/학생/관리자), 샘플 프로젝트, 샘플 Python 교재(.docx)를 생성하고
전체 파이프라인(추출-Chunking-Embedding-문제생성-검증-승인-학생풀이)을 한 차례
실행하여 화면을 바로 확인할 수 있는 데모 상태를 만든다.

실행: python -m scripts.seed  (backend/ 디렉터리에서)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import datetime, timezone

from docx import Document as DocxDocument

from app.agents.pipeline import Slot, run_generation_pipeline
from app.core.config import STORAGE_DIR
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.models import (
    Citation,
    Material,
    MaterialChunk,
    Project,
    Question,
    Student,
    StudentAnswer,
    User,
    VerificationResult,
)
from app.services.document_processing import chunk_blocks, extract_blocks
from app.services.embeddings import embed_batch
from app.services.error_analysis import record_error_pattern, update_learning_history
from app.services.grading import grade_answer


def build_demo_docx(path: Path) -> None:
    doc = DocxDocument()
    doc.add_heading("Python 프로그래밍 기초 - 3차시: 반복문과 함수", level=1)

    sections = [
        (
            "변수와 자료형",
            "변수는 데이터를 저장하는 이름이 붙은 공간이다. 파이썬에서는 변수를 선언할 때 "
            "별도의 타입 키워드가 필요하지 않으며, 값을 대입하는 순간 자료형이 결정된다.",
            None,
        ),
        (
            "반복문 for",
            "for 문은 리스트, 문자열, range 객체와 같은 반복 가능한 객체의 원소를 순서대로 "
            "꺼내어 처리할 때 사용하는 반복문이다.",
            "total = 0\nfor i in range(1, 6):\n    total += i\nprint(total)",
        ),
        (
            "조건문 if",
            "if 문은 조건식의 참/거짓 여부에 따라 서로 다른 코드 블록을 실행하는 제어 구조이다.",
            "numbers = [3, 8, 15, 22, 4]\ncount = 0\nfor n in numbers:\n    if n % 2 == 0:\n        count += 1\nprint(count)",
        ),
        (
            "함수 정의",
            "함수는 def 키워드로 정의하며, 반복적으로 사용하는 코드 블록을 이름 붙여 재사용할 수 있게 해준다.",
            "def square(x):\n    return x * x\n\nresult = square(7)\nprint(result)",
        ),
        (
            "리스트 컴프리헨션",
            "리스트 컴프리헨션은 대괄호 안에 반복문과 조건문을 결합하여 새로운 리스트를 "
            "간결하게 생성하는 파이썬 문법이다.",
            "values = [n for n in range(10) if n % 3 == 0]\nprint(values)",
        ),
    ]

    for title, explanation, code in sections:
        doc.add_heading(title, level=2)
        doc.add_paragraph(explanation)
        if code:
            p = doc.add_paragraph()
            run = p.add_run(code)
            run.font.name = "Consolas"

    doc.save(str(path))


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        instructor = db.query(User).filter(User.email == "instructor@demo.com").first()
        if not instructor:
            instructor = User(
                email="instructor@demo.com",
                password_hash=hash_password("instructor123"),
                display_name="김강사",
                role="instructor",
            )
            db.add(instructor)

        student_user = db.query(User).filter(User.email == "student@demo.com").first()
        if not student_user:
            student_user = User(
                email="student@demo.com",
                password_hash=hash_password("student123"),
                display_name="이학생",
                role="student",
            )
            db.add(student_user)

        admin_user = db.query(User).filter(User.email == "admin@demo.com").first()
        if not admin_user:
            admin_user = User(
                email="admin@demo.com",
                password_hash=hash_password("admin123"),
                display_name="박관리자",
                role="admin",
            )
            db.add(admin_user)
        db.flush()

        project = db.query(Project).filter(Project.course_name == "Python 프로그래밍 기초").first()
        if not project:
            project = Project(
                course_name="Python 프로그래밍 기초",
                lesson_name="3차시 - 반복문과 함수",
                ncs_code="NCS-1013020105",
                owner_id=instructor.id,
            )
            db.add(project)
            db.flush()

        material = db.query(Material).filter(Material.project_id == project.id).first()
        if not material:
            project_dir = STORAGE_DIR / project.id
            project_dir.mkdir(parents=True, exist_ok=True)
            material = Material(project_id=project.id, file_name="python_basics_lesson3.docx", status="processing")
            db.add(material)
            db.flush()

            docx_path = project_dir / f"{material.id}.docx"
            build_demo_docx(docx_path)
            material.storage_uri = str(docx_path)
            db.add(material)
            db.flush()

            blocks = extract_blocks(str(docx_path), material.file_name)
            chunks = chunk_blocks(blocks)
            vectors = embed_batch([c.text for c in chunks])
            for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
                db.add(
                    MaterialChunk(
                        material_id=material.id,
                        project_id=project.id,
                        text=chunk.text,
                        block_type=chunk.block_type,
                        page=chunk.page,
                        chunk_index=idx,
                        embedding=vector,
                        status="active",
                    )
                )
            material.status = "active"
            db.add(material)
            db.commit()
            print(f"교재 처리 완료: {len(chunks)}개 Chunk 생성")

        existing_questions = db.query(Question).filter(Question.project_id == project.id).count()
        if existing_questions == 0:
            chunks = [
                {
                    "chunk_id": c.id,
                    "text": c.text,
                    "score": 1.0,
                    "file_name": material.file_name,
                    "page": c.page,
                    "block_type": c.block_type,
                }
                for c in db.query(MaterialChunk).filter(MaterialChunk.project_id == project.id).all()
            ]
            slots = (
                [Slot(q_type="multiple_choice", difficulty="medium", attempts=0) for _ in range(4)]
                + [Slot(q_type="short_answer", difficulty="medium", attempts=0) for _ in range(3)]
                + [Slot(q_type="practice", difficulty="medium", attempts=0) for _ in range(1)]
            )
            state = run_generation_pipeline(project.id, chunks, slots, [], None, "medium")

            created = []
            for item in state["results"]:
                draft, verification = item["draft"], item["verification"]
                if verification is None:
                    continue
                q = Question(
                    project_id=project.id,
                    type=draft["type"],
                    difficulty=draft["difficulty"],
                    concept=draft["concept"],
                    body=draft["body"],
                    options=draft.get("options"),
                    answer=draft["answer"],
                    accepted_answers=draft.get("accepted_answers"),
                    explanation=draft.get("explanation", ""),
                    scenario=draft.get("scenario"),
                    validation_status="passed" if verification["passed"] else "failed",
                    approval_status="approved" if verification["passed"] else "pending",
                    approved_by=instructor.id if verification["passed"] else None,
                    approved_at=datetime.now(timezone.utc) if verification["passed"] else None,
                    prompt_version="heuristic-v1",
                )
                db.add(q)
                db.flush()
                source_chunk = draft.get("source_chunk")
                if source_chunk:
                    db.add(
                        Citation(
                            target_type="question",
                            target_id=q.id,
                            question_id=q.id,
                            chunk_id=source_chunk["chunk_id"],
                            excerpt=source_chunk["text"][:500],
                            score=source_chunk.get("score", 0.0),
                            file_name=source_chunk.get("file_name"),
                            page=source_chunk.get("page"),
                        )
                    )
                db.add(
                    VerificationResult(
                        question_id=q.id,
                        passed=verification["passed"],
                        score=verification["score"],
                        checks=verification["checks"],
                        issues=verification["issues"],
                    )
                )
                created.append(q)
            db.commit()
            print(f"문제 생성 완료: {len(created)}개 (승인 {sum(1 for q in created if q.approval_status == 'approved')}개)")

        student = db.query(Student).filter(Student.user_id == student_user.id, Student.project_id == project.id).first()
        if not student:
            student = Student(user_id=student_user.id, project_id=project.id, display_name=student_user.display_name)
            db.add(student)
            db.flush()

            approved_questions = (
                db.query(Question)
                .filter(Question.project_id == project.id, Question.approval_status == "approved")
                .all()
            )
            for i, q in enumerate(approved_questions):
                # 짝수 인덱스는 정답 제출, 홀수 인덱스는 오답 제출하여 데모 데이터를 다양화
                if q.type == "multiple_choice":
                    submitted = q.answer if i % 2 == 0 else next((o for o in (q.options or []) if o != q.answer), q.answer)
                elif q.type == "short_answer":
                    submitted = q.answer if i % 2 == 0 else "오답예시"
                else:
                    submitted = "제출 코드 예시"

                grading = grade_answer(q, submitted)
                answer = StudentAnswer(
                    student_id=student.id,
                    question_id=q.id,
                    answer=submitted,
                    is_correct=grading["is_correct"],
                    score=grading["score"],
                    attempt_no=1,
                    method=grading["method"],
                    confidence=grading["confidence"],
                    needs_review=grading["needs_review"],
                    grading_evidence=grading["evidence"],
                )
                db.add(answer)
                db.flush()
                if grading["is_correct"] is not None:
                    update_learning_history(db, student, q.concept, grading["is_correct"])
                    if grading["is_correct"] is False:
                        record_error_pattern(db, student, q, answer)
            db.commit()
            print("학생 데모 풀이 데이터 생성 완료")

        print("\n=== 데모 계정 ===")
        print("강사: instructor@demo.com / instructor123")
        print("학생: student@demo.com / student123")
        print("관리자: admin@demo.com / admin123")
    finally:
        db.close()


if __name__ == "__main__":
    main()

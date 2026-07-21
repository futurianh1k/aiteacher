"""PRD F-09, 30장 DOCX 문제집 생성 설계.

승인된(approved) 구조화 데이터를 DOCX 템플릿에 삽입하는 결정론적 방식으로 생성한다.
학생용은 정답/해설/근거를 제외하고, 강사용은 정답지·해설·평가기준·근거를 포함한다.
"""
import random
from datetime import datetime, timezone

from docx import Document
from docx.shared import Pt

from app.models.models import Project, Question

TYPE_LABEL = {"multiple_choice": "객관식", "short_answer": "단답형", "practice": "실습형"}
DIFF_LABEL = {"easy": "하", "medium": "중", "hard": "상"}


def build_docx(
    project: Project,
    questions: list[Question],
    variant: str,
    include_citation: bool,
    shuffle: bool,
    output_path: str,
) -> None:
    ordered = list(questions)
    if shuffle:
        random.shuffle(ordered)

    doc = Document()

    # 표지
    doc.add_heading(f"{project.course_name} - {project.lesson_name}", level=0)
    cover = doc.add_table(rows=0, cols=2)
    for label, value in [
        ("프로젝트", f"{project.course_name} / {project.lesson_name}"),
        ("NCS", project.ncs_code or "-"),
        ("버전", variant.upper()),
        ("생성일", datetime.now(timezone.utc).strftime("%Y-%m-%d")),
        ("문항 수", str(len(ordered))),
    ]:
        row = cover.add_row()
        row.cells[0].text = label
        row.cells[1].text = value
    doc.add_page_break()

    doc.add_heading("문제" if variant == "student" else "문제 및 정답지", level=1)

    for idx, q in enumerate(ordered, start=1):
        doc.add_heading(f"{idx}. [{TYPE_LABEL.get(q.type, q.type)} / 난이도 {DIFF_LABEL.get(q.difficulty, q.difficulty)}] {q.concept}", level=2)
        p = doc.add_paragraph(q.body)
        p.style.font.size = Pt(11)

        if q.type == "multiple_choice" and q.options:
            for i, opt in enumerate(q.options, start=1):
                doc.add_paragraph(f"    {i}) {opt}")
        elif q.type == "short_answer":
            doc.add_paragraph("    답: ______________________________")
        elif q.type == "practice":
            scenario = q.scenario or {}
            doc.add_paragraph(f"배경: {scenario.get('background', '')}")
            doc.add_paragraph(f"목표: {scenario.get('goal', '')}")
            if scenario.get("requirements"):
                doc.add_paragraph("요구사항:")
                for r in scenario["requirements"]:
                    doc.add_paragraph(f"  - {r}")
            if scenario.get("procedure"):
                doc.add_paragraph("절차:")
                for s in scenario["procedure"]:
                    doc.add_paragraph(f"  - {s}")
            if scenario.get("deliverables"):
                doc.add_paragraph("제출물: " + ", ".join(scenario["deliverables"]))

        if variant == "instructor":
            doc.add_paragraph(f"[정답] {q.answer}").bold = True
            if q.explanation:
                doc.add_paragraph(f"[해설] {q.explanation}")
            if q.type == "practice" and (q.scenario or {}).get("rubric"):
                doc.add_paragraph("[평가 기준]")
                for r in q.scenario["rubric"]:
                    doc.add_paragraph(f"  - {r['criterion']} ({r['points']}점)")
            if include_citation and q.citations:
                doc.add_paragraph("[근거]")
                for c in q.citations:
                    loc = f"{c.file_name or ''}" + (f" p.{c.page}" if c.page else "")
                    doc.add_paragraph(f"  - {loc}: {c.excerpt[:200]}")

        doc.add_paragraph("")

    doc.save(output_path)

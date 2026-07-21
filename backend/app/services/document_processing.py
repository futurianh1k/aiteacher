"""PRD 19장: 교재 처리 및 RAG 구축 파이프라인.

파일 업로드 -> 텍스트 추출 -> 구조 분석(제목/문단/코드블록) -> Chunking -> Embedding -> 저장.
코드 블록은 들여쓰기를 보존하고 문맥 중간에서 분리되지 않도록 별도 처리한다 (19장 하단 주석).
"""
import re
from dataclasses import dataclass

from docx import Document as DocxDocument
from pypdf import PdfReader

CODE_HINTS = re.compile(r"^(def |class |import |from |for |while |if |print\(|@|    |\t)")
_HANGUL_RE = re.compile(r"[가-힣]")


@dataclass
class Block:
    text: str
    block_type: str  # heading|paragraph|code
    page: int | None


def extract_blocks(file_path: str, filename: str) -> list[Block]:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return _extract_pdf(file_path)
    if lower.endswith(".docx"):
        return _extract_docx(file_path)
    raise ValueError(f"지원하지 않는 파일 형식입니다: {filename}")


def _looks_like_code(line: str) -> bool:
    # 한글(교재 설명문)이 포함된 줄은 우연히 'for/if' 등으로 시작하더라도 코드가 아니다.
    if _HANGUL_RE.search(line):
        return False
    return bool(CODE_HINTS.match(line)) or line.strip().endswith(":")


def _extract_pdf(file_path: str) -> list[Block]:
    reader = PdfReader(file_path)
    blocks: list[Block] = []
    for page_num, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        if not raw.strip():
            continue
        blocks.extend(_split_into_blocks(raw, page=page_num))
    return blocks


def _extract_docx(file_path: str) -> list[Block]:
    doc = DocxDocument(file_path)
    blocks: list[Block] = []
    buffer: list[str] = []
    code_buffer: list[str] = []

    def flush_paragraph():
        if buffer:
            text = "\n".join(buffer).strip()
            if text:
                blocks.append(Block(text=text, block_type="paragraph", page=None))
            buffer.clear()

    def flush_code():
        if code_buffer:
            text = "\n".join(code_buffer).strip("\n")
            if text.strip():
                blocks.append(Block(text=text, block_type="code", page=None))
            code_buffer.clear()

    for para in doc.paragraphs:
        style = (para.style.name or "").lower() if para.style else ""
        text = para.text
        is_monospace = any(
            run.font.name and "courier" in run.font.name.lower() or run.font.name and "consolas" in (run.font.name or "").lower()
            for run in para.runs
        )
        if "heading" in style or "title" in style:
            flush_paragraph()
            flush_code()
            if text.strip():
                blocks.append(Block(text=text.strip(), block_type="heading", page=None))
            continue
        if is_monospace or _looks_like_code(text):
            flush_paragraph()
            code_buffer.append(text)
            continue
        flush_code()
        if not text.strip():
            flush_paragraph()
        else:
            buffer.append(text)

    flush_paragraph()
    flush_code()

    for table in doc.tables:
        rows = []
        for row in table.rows:
            rows.append(" | ".join(cell.text.strip() for cell in row.cells))
        if rows:
            blocks.append(Block(text="\n".join(rows), block_type="table", page=None))

    return blocks


def _split_into_blocks(raw_text: str, page: int | None) -> list[Block]:
    lines = raw_text.split("\n")
    blocks: list[Block] = []
    buffer: list[str] = []
    code_buffer: list[str] = []

    def flush_paragraph():
        if buffer:
            text = "\n".join(buffer).strip()
            if text:
                blocks.append(Block(text=text, block_type="paragraph", page=page))
            buffer.clear()

    def flush_code():
        if code_buffer:
            text = "\n".join(code_buffer).strip("\n")
            if text.strip():
                blocks.append(Block(text=text, block_type="code", page=page))
            code_buffer.clear()

    for line in lines:
        if _looks_like_code(line) and line.strip():
            flush_paragraph()
            code_buffer.append(line)
        elif not line.strip():
            flush_paragraph()
            flush_code()
        else:
            flush_code()
            buffer.append(line)

    flush_paragraph()
    flush_code()
    return blocks


def chunk_blocks(blocks: list[Block], max_chars: int = 900) -> list[Block]:
    """제목 구조를 유지하며 문단을 병합하고 코드 블록은 분리하지 않는다."""
    chunks: list[Block] = []
    current_heading = ""
    buffer = ""
    buffer_page: int | None = None

    def flush():
        nonlocal buffer, buffer_page
        text = buffer.strip()
        if text:
            prefixed = f"[{current_heading}]\n{text}" if current_heading else text
            chunks.append(Block(text=prefixed, block_type="paragraph", page=buffer_page))
        buffer = ""
        buffer_page = None

    for block in blocks:
        if block.block_type == "heading":
            flush()
            current_heading = block.text
            continue
        if block.block_type == "code":
            flush()
            prefixed = f"[{current_heading}]\n{block.text}" if current_heading else block.text
            chunks.append(Block(text=prefixed, block_type="code", page=block.page))
            continue
        if block.block_type == "table":
            flush()
            chunks.append(Block(text=block.text, block_type="table", page=block.page))
            continue
        if buffer_page is None:
            buffer_page = block.page
        if len(buffer) + len(block.text) > max_chars and buffer:
            flush()
            buffer_page = block.page
        buffer += ("\n\n" if buffer else "") + block.text

    flush()
    return [c for c in chunks if c.text.strip()]

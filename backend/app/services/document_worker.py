"""PRD 19장/F-02 Document Worker: 업로드 -> 추출 -> Chunking -> Embedding -> 색인.

BackgroundTasks 로 실행되므로 요청 스코프 세션과 분리된 자체 세션을 사용한다.
"""
from app.core.database import SessionLocal
from app.models.models import AgentRun, Material, MaterialChunk
from app.services.agent_run import finish_run, update_run
from app.services.document_processing import chunk_blocks, extract_blocks
from app.services.embeddings import embed_batch


def process_material_job(material_id: str, run_id: str) -> None:
    db = SessionLocal()
    try:
        material = db.get(Material, material_id)
        run = db.get(AgentRun, run_id)
        if material is None or run is None:
            return
        try:
            material.status = "processing"
            db.add(material)
            db.flush()
            update_run(db, run, progress=10, current_step="extracting")

            blocks = extract_blocks(material.storage_uri, material.file_name)
            update_run(db, run, progress=40, current_step="chunking")

            chunks = chunk_blocks(blocks)
            if not chunks:
                raise ValueError("추출된 콘텐츠가 없습니다 (스캔본이거나 지원하지 않는 구조일 수 있습니다).")

            update_run(db, run, progress=60, current_step="embedding")
            vectors = embed_batch([c.text for c in chunks])

            update_run(db, run, progress=85, current_step="indexing")
            db.query(MaterialChunk).filter(MaterialChunk.material_id == material.id).delete()
            for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
                db.add(
                    MaterialChunk(
                        material_id=material.id,
                        project_id=material.project_id,
                        text=chunk.text,
                        block_type=chunk.block_type,
                        page=chunk.page,
                        chunk_index=idx,
                        embedding=vector,
                        status="active",
                    )
                )
            material.status = "active"
            material.error = None
            db.add(material)
            finish_run(db, run, success=True, result={"chunk_count": len(chunks)})
            db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            material = db.get(Material, material_id)
            run = db.get(AgentRun, run_id)
            material.status = "failed"
            material.error = str(exc)
            db.add(material)
            finish_run(db, run, success=False, error=str(exc))
            db.commit()
    finally:
        db.close()

import uuid
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, UploadFile, status
from sqlalchemy import select

from app.api.deps import DBSession
from app.config import settings
from app.models.chunk import DocumentChunk
from app.models.document import Document, DocumentStatus
from app.schemas.document import DocumentResponse, DocumentStatusResponse
from app.services.cache_service import invalidate_collection_cache
from app.tasks.celery_app import celery

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "text/markdown": "md",
    "text/plain": "txt",
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile, db: DBSession, collection_id: UUID | None = None):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type: {file.content_type}. Allowed: pdf, md, txt",
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds 50 MB limit",
        )

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    doc_id = uuid.uuid4()
    suffix = ALLOWED_TYPES[file.content_type]
    file_path = upload_dir / f"{doc_id}.{suffix}"
    file_path.write_bytes(content)

    document = Document(
        id=doc_id,
        filename=file.filename,
        file_type=suffix,
        file_path=str(file_path),
        file_size=len(content),
        status=DocumentStatus.uploaded,
        collection_id=collection_id,
    )
    db.add(document)
    await db.flush()

    celery.send_task("app.tasks.document_tasks.process_document", args=[str(doc_id)])

    return document


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(document_id: UUID, db: DBSession):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return document


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: UUID, db: DBSession):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: UUID, db: DBSession):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    file_path = Path(document.file_path)
    if file_path.exists():
        file_path.unlink()

    collection_id = document.collection_id
    await db.delete(document)
    if collection_id:
        await invalidate_collection_cache(collection_id)


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    db: DBSession,
    collection_id: UUID | None = Query(default=None),
    status: DocumentStatus | None = Query(default=None),
):
    query = select(Document).order_by(Document.created_at.desc())
    if collection_id:
        query = query.where(Document.collection_id == collection_id)
    if status:
        query = query.where(Document.status == status)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{document_id}/chunks")
async def list_chunks(
    document_id: UUID,
    db: DBSession,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    result = await db.execute(select(Document).where(Document.id == document_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    chunks_result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
        .offset(offset)
        .limit(limit)
    )
    chunks = chunks_result.scalars().all()
    return [
        {
            "id": str(c.id),
            "chunk_index": c.chunk_index,
            "content": c.content,
            "token_count": c.token_count,
            "chunk_metadata": c.chunk_metadata,
        }
        for c in chunks
    ]


@router.post("/{document_id}/reprocess", response_model=DocumentStatusResponse)
async def reprocess_document(document_id: UUID, db: DBSession):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # delete existing chunks before reprocessing
    chunks_result = await db.execute(
        select(DocumentChunk).where(DocumentChunk.document_id == document_id)
    )
    for chunk in chunks_result.scalars().all():
        await db.delete(chunk)

    document.status = DocumentStatus.uploaded
    document.chunk_count = 0
    document.error_message = None
    await db.flush()

    celery.send_task("app.tasks.document_tasks.process_document", args=[str(document_id)])

    if document.collection_id:
        await invalidate_collection_cache(document.collection_id)

    return document


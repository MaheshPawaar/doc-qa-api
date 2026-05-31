import time
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import DBSession
from app.models.document import Document, DocumentStatus
from app.models.query_log import QueryLog
from app.services.cache_service import get_cached_answer, set_cached_answer
from app.services.embedding_service import embed_text
from app.services.llm_service import get_answer
from app.services.retrieval_service import retrieve_chunks

router = APIRouter(prefix="/ask", tags=["ask"])


class AskRequest(BaseModel):
    question: str
    document_ids: list[UUID]
    collection_id: UUID | None = None
    top_k: int = 5
    model: str | None = None


class AskResponse(BaseModel):
    answer: str
    citations: list[dict]
    model: str
    tokens_used: int
    cache_hit: bool
    response_time_ms: int


@router.post("", response_model=AskResponse)
async def ask(request: AskRequest, db: DBSession):
    start = time.monotonic()

    # verify all documents are ready
    result = await db.execute(
        select(Document).where(Document.id.in_(request.document_ids))
    )
    documents = result.scalars().all()

    if len(documents) != len(request.document_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more documents not found")

    not_ready = [d for d in documents if d.status != DocumentStatus.ready]
    if not_ready:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Documents not ready: {[str(d.id) for d in not_ready]}",
        )

    # check cache
    cached = await get_cached_answer(
        request.question, request.collection_id, request.document_ids, request.top_k
    )
    if cached:
        elapsed = int((time.monotonic() - start) * 1000)
        return AskResponse(**cached, cache_hit=True, response_time_ms=elapsed)

    # embed question → retrieve chunks → get answer
    query_vector = await embed_text(request.question)
    chunks = await retrieve_chunks(db, query_vector, request.document_ids, request.top_k)

    if not chunks:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No chunks found for these documents")

    result_data = await get_answer(request.question, chunks, model=request.model)

    elapsed = int((time.monotonic() - start) * 1000)

    # cache the result
    await set_cached_answer(
        request.question, request.collection_id, request.document_ids, request.top_k, result_data
    )

    # log to query_logs
    log = QueryLog(
        question=request.question,
        answer=result_data["answer"],
        collection_id=request.collection_id,
        document_ids=request.document_ids,
        chunks_retrieved=len(chunks),
        llm_model=result_data["model"],
        llm_tokens_used=result_data["tokens_used"],
        response_time_ms=elapsed,
        cache_hit=False,
    )
    db.add(log)
    await db.commit()

    return AskResponse(**result_data, cache_hit=False, response_time_ms=elapsed)

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def retrieve_chunks(
    db: AsyncSession,
    query_embedding: list[float],
    document_ids: list[UUID],
    top_k: int = 5,
) -> list[dict]:
    sql = text("""
        SELECT id, document_id, content, chunk_metadata,
        1 - (embedding <=> CAST(:embedding AS vector)) AS relevance_score
        FROM document_chunks
        WHERE document_id = ANY(:doc_ids)
        ORDER BY embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k
    """)

    result = await db.execute(
        sql,
        {
            "embedding": str(query_embedding),
            "doc_ids": document_ids,
            "top_k": top_k,
        },
    )

    rows = result.mappings().all()
    return [dict(row) for row in rows]

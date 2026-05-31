import uuid
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch

from app.models.document import DocumentStatus


async def _create_ready_document(client: AsyncClient, sample_txt_file, mock_celery_task) -> str:
    name, content, mime = sample_txt_file
    upload = await client.post("/api/v1/documents/upload", files={"file": (name, content, mime)})
    doc_id = upload.json()["id"]

    # manually set status to ready via DB override
    from tests.conftest import TestSessionLocal
    from sqlalchemy import update
    from app.models.document import Document
    async with TestSessionLocal() as session:
        await session.execute(
            update(Document).where(Document.id == uuid.UUID(doc_id)).values(status=DocumentStatus.ready)
        )
        await session.commit()

    return doc_id


async def test_ask_document_not_found(client: AsyncClient):
    response = await client.post(
        "/api/v1/ask",
        json={
            "question": "What is this about?",
            "document_ids": ["00000000-0000-0000-0000-000000000000"],
        },
    )
    assert response.status_code == 404


async def test_ask_document_not_ready(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    upload = await client.post("/api/v1/documents/upload", files={"file": (name, content, mime)})
    doc_id = upload.json()["id"]

    response = await client.post(
        "/api/v1/ask",
        json={"question": "What is this about?", "document_ids": [doc_id]},
    )
    assert response.status_code == 422


async def test_ask_success(client: AsyncClient, sample_txt_file, mock_celery_task):
    doc_id = await _create_ready_document(client, sample_txt_file, mock_celery_task)

    mock_chunks = [
        {
            "id": uuid.uuid4(),
            "document_id": uuid.UUID(doc_id),
            "content": "This is a sample text document for testing.",
            "chunk_metadata": {},
            "relevance_score": 0.95,
        }
    ]

    with patch("app.api.v1.ask.embed_text", new_callable=AsyncMock) as mock_embed, \
         patch("app.api.v1.ask.retrieve_chunks", new_callable=AsyncMock) as mock_retrieve, \
         patch("app.api.v1.ask.get_answer", new_callable=AsyncMock) as mock_answer:

        mock_embed.return_value = [0.1] * 1536
        mock_retrieve.return_value = mock_chunks
        mock_answer.return_value = {
            "answer": "This is a test document.",
            "citations": [],
            "model": "groq/llama-3.1-8b-instant",
            "tokens_used": 100,
        }

        response = await client.post(
            "/api/v1/ask",
            json={"question": "What is this about?", "document_ids": [doc_id]},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "This is a test document."
    assert data["cache_hit"] is False


async def test_ask_cache_hit(client: AsyncClient, sample_txt_file, mock_celery_task):
    doc_id = await _create_ready_document(client, sample_txt_file, mock_celery_task)

    cached_data = {
        "answer": "Cached answer",
        "citations": [],
        "model": "groq/llama-3.1-8b-instant",
        "tokens_used": 0,
    }

    with patch("app.api.v1.ask.get_cached_answer", new_callable=AsyncMock) as mock_cache:
        mock_cache.return_value = cached_data

        response = await client.post(
            "/api/v1/ask",
            json={"question": "What is this about?", "document_ids": [doc_id]},
        )

    assert response.status_code == 200
    assert response.json()["cache_hit"] is True
    assert response.json()["answer"] == "Cached answer"

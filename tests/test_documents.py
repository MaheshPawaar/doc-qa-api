import pytest
from httpx import AsyncClient


async def test_upload_txt(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    response = await client.post(
        "/api/v1/documents/upload",
        files={"file": (name, content, mime)},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["filename"] == "test.txt"
    assert data["status"] == "uploaded"
    assert data["file_type"] == "txt"
    mock_celery_task.assert_called_once()


async def test_upload_invalid_type(client: AsyncClient):
    response = await client.post(
        "/api/v1/documents/upload",
        files={"file": ("test.csv", b"a,b,c", "text/csv")},
    )
    assert response.status_code == 415


async def test_get_document(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    upload = await client.post(
        "/api/v1/documents/upload",
        files={"file": (name, content, mime)},
    )
    doc_id = upload.json()["id"]

    response = await client.get(f"/api/v1/documents/{doc_id}")
    assert response.status_code == 200
    assert response.json()["id"] == doc_id


async def test_get_document_not_found(client: AsyncClient):
    response = await client.get("/api/v1/documents/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


async def test_list_documents(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    await client.post("/api/v1/documents/upload", files={"file": (name, content, mime)})
    content.seek(0)
    await client.post("/api/v1/documents/upload", files={"file": (name, content, mime)})

    response = await client.get("/api/v1/documents")
    assert response.status_code == 200
    assert len(response.json()) == 2


async def test_delete_document(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    upload = await client.post(
        "/api/v1/documents/upload",
        files={"file": (name, content, mime)},
    )
    doc_id = upload.json()["id"]

    response = await client.delete(f"/api/v1/documents/{doc_id}")
    assert response.status_code == 204

    response = await client.get(f"/api/v1/documents/{doc_id}")
    assert response.status_code == 404


async def test_document_status(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    upload = await client.post(
        "/api/v1/documents/upload",
        files={"file": (name, content, mime)},
    )
    doc_id = upload.json()["id"]

    response = await client.get(f"/api/v1/documents/{doc_id}/status")
    assert response.status_code == 200
    assert response.json()["status"] == "uploaded"


async def test_reprocess_document(client: AsyncClient, sample_txt_file, mock_celery_task):
    name, content, mime = sample_txt_file
    upload = await client.post(
        "/api/v1/documents/upload",
        files={"file": (name, content, mime)},
    )
    doc_id = upload.json()["id"]

    response = await client.post(f"/api/v1/documents/{doc_id}/reprocess")
    assert response.status_code == 200
    assert response.json()["status"] == "uploaded"

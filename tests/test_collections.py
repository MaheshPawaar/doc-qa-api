import pytest
from httpx import AsyncClient


async def test_create_collection(client: AsyncClient):
    response = await client.post(
        "/api/v1/collections",
        json={"name": "Test Collection", "description": "A test collection"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Collection"
    assert data["document_count"] == 0


async def test_list_collections(client: AsyncClient):
    await client.post("/api/v1/collections", json={"name": "Col 1"})
    await client.post("/api/v1/collections", json={"name": "Col 2"})

    response = await client.get("/api/v1/collections")
    assert response.status_code == 200
    assert len(response.json()) == 2


async def test_get_collection(client: AsyncClient):
    create = await client.post("/api/v1/collections", json={"name": "My Col"})
    col_id = create.json()["id"]

    response = await client.get(f"/api/v1/collections/{col_id}")
    assert response.status_code == 200
    assert response.json()["id"] == col_id


async def test_get_collection_not_found(client: AsyncClient):
    response = await client.get("/api/v1/collections/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


async def test_update_collection(client: AsyncClient):
    create = await client.post("/api/v1/collections", json={"name": "Old Name"})
    col_id = create.json()["id"]

    response = await client.put(
        f"/api/v1/collections/{col_id}",
        json={"name": "New Name", "description": "Updated"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


async def test_delete_collection(client: AsyncClient):
    create = await client.post("/api/v1/collections", json={"name": "To Delete"})
    col_id = create.json()["id"]

    response = await client.delete(f"/api/v1/collections/{col_id}")
    assert response.status_code == 204

    response = await client.get(f"/api/v1/collections/{col_id}")
    assert response.status_code == 404


async def test_add_document_to_collection(client: AsyncClient, sample_txt_file, mock_celery_task):
    create_col = await client.post("/api/v1/collections", json={"name": "My Col"})
    col_id = create_col.json()["id"]

    name, content, mime = sample_txt_file
    upload = await client.post("/api/v1/documents/upload", files={"file": (name, content, mime)})
    doc_id = upload.json()["id"]

    response = await client.post(f"/api/v1/collections/{col_id}/documents/{doc_id}")
    assert response.status_code == 200
    assert response.json()["document_count"] == 1

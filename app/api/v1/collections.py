from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import DBSession
from app.models.collection import Collection
from app.models.document import Document
from app.schemas.collection import CollectionCreate, CollectionResponse
from app.services.cache_service import invalidate_collection_cache

router = APIRouter(prefix="/collections", tags=["collections"])


@router.post("", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED)
async def create_collection(body: CollectionCreate, db: DBSession):
    collection = Collection(name=body.name, description=body.description)
    db.add(collection)
    await db.flush()
    return collection


@router.get("", response_model=list[CollectionResponse])
async def list_collections(db: DBSession):
    result = await db.execute(select(Collection).order_by(Collection.created_at.desc()))
    return result.scalars().all()


@router.get("/{collection_id}", response_model=CollectionResponse)
async def get_collection(collection_id: UUID, db: DBSession):
    result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = result.scalar_one_or_none()
    if not collection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    return collection


@router.put("/{collection_id}", response_model=CollectionResponse)
async def update_collection(collection_id: UUID, body: CollectionCreate, db: DBSession):
    result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = result.scalar_one_or_none()
    if not collection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    collection.name = body.name
    collection.description = body.description
    await db.commit()
    await db.refresh(collection)
    return collection


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(collection_id: UUID, db: DBSession):
    result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = result.scalar_one_or_none()
    if not collection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    await db.delete(collection)
    await invalidate_collection_cache(collection_id)


@router.post("/{collection_id}/documents/{document_id}", response_model=CollectionResponse)
async def add_document_to_collection(collection_id: UUID, document_id: UUID, db: DBSession):
    col_result = await db.execute(select(Collection).where(Collection.id == collection_id))
    collection = col_result.scalar_one_or_none()
    if not collection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")

    doc_result = await db.execute(select(Document).where(Document.id == document_id))
    document = doc_result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    document.collection_id = collection_id
    collection.document_count += 1
    await db.commit()
    await db.refresh(collection)
    await invalidate_collection_cache(collection_id)
    return collection

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.models.document import DocumentStatus


class DocumentResponse(BaseModel):
    id: UUID
    filename: str
    file_type: str
    file_size: int
    status: DocumentStatus
    error_message: str | None
    chunk_count: int
    collection_id: UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentStatusResponse(BaseModel):
    id: UUID
    status: DocumentStatus
    error_message: str | None
    chunk_count: int

    model_config = {"from_attributes": True}

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.tasks.celery_app import celery
from app.config import settings
from app.models.document import Document, DocumentStatus
from app.models.chunk import DocumentChunk


async def _process(document_id: str):
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as db:
        # fetch document
        from sqlalchemy import select

        result = await db.execute(
            select(Document).where(Document.id == uuid.UUID(document_id))
        )
        doc = result.scalar_one()

        try:
            # step 1 - processing
            doc.status = DocumentStatus.processing
            await db.commit()

            # step 2 - parse
            text = _parse(doc.file_path, doc.file_type)

            # step 3 - chunk
            doc.status = DocumentStatus.chunking
            await db.commit()

            chunks = _chunk(text)
            doc.chunk_count = len(chunks)

            chunk_records = []
            for i, content in enumerate(chunks):
                chunk = DocumentChunk(
                    document_id=doc.id,
                    chunk_index=i,
                    content=content,
                    chunk_metadata={"chunk_index": i},
                    token_count=len(content.split()),
                )
                db.add(chunk)
                chunk_records.append(chunk)
            await db.commit()

            # step 4 - embed
            doc.status = DocumentStatus.embedding
            await db.commit()

            await _embed(chunk_records, db)

            # step 5 - ready
            doc.status = DocumentStatus.ready
            await db.commit()

        except Exception as e:
            doc.status = DocumentStatus.failed
            doc.error_message = str(e)
            await db.commit()
            raise


def _parse(file_path: str, file_type: str) -> str:
    if file_type == "pdf":
        from langchain_community.document_loaders import PyMuPDFLoader

        loader = PyMuPDFLoader(file_path)
        docs = loader.load()
        return "\n".join(doc.page_content for doc in docs)
    else:
        from langchain_community.document_loaders import TextLoader

        loader = TextLoader(file_path, encoding="utf-8")
        docs = loader.load()
        return docs[0].page_content


def _chunk(text: str) -> list[str]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    return splitter.split_text(text)


async def _embed(chunk_records: list[DocumentChunk], db):
    from app.services.embedding_service import embed_batch

    batch_size = settings.embedding_batch_size
    for i in range(0, len(chunk_records), batch_size):
        batch = chunk_records[i : i + batch_size]
        vectors = await embed_batch([c.content for c in batch])
        for chunk, vector in zip(batch, vectors):
            chunk.embedding = vector
    await db.commit()


@celery.task(name="app.tasks.document_tasks.process_document", bind=True, max_retries=3)
def process_document(self, document_id: str):
    try:
        asyncio.run(_process(document_id))
    except Exception as e:
        raise self.retry(exc=e, countdown=10 * (3**self.request.retries))

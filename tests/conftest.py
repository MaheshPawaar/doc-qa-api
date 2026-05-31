import asyncio
import io
from unittest.mock import patch

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import text
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.database import Base, get_db
from app.main import app

_parts = settings.database_url.rsplit("/", 1)
TEST_DATABASE_URL = _parts[0] + "/docqa_test"

engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
TestSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def pytest_configure(config):
    async def _setup():
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.run_sync(Base.metadata.create_all)
    asyncio.run(_setup())


def pytest_unconfigure(config):
    async def _teardown():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all, checkfirst=False)
    asyncio.run(_teardown())


@pytest.fixture(autouse=True)
async def clean_tables():
    yield
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest.fixture
async def client():
    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
def sample_txt_file():
    content = b"This is a sample text document for testing. It contains some content about machine learning and AI."
    return ("test.txt", io.BytesIO(content), "text/plain")


@pytest.fixture
def sample_pdf_file():
    content = b"%PDF-1.4 test content"
    return ("test.pdf", io.BytesIO(content), "application/pdf")


@pytest.fixture
def mock_celery_task():
    with patch("app.api.v1.documents.celery.send_task") as mock:
        yield mock


@pytest.fixture(autouse=True)
def mock_redis_cache():
    with patch("app.services.cache_service.get_redis") as mock:
        redis_mock = mock.return_value
        redis_mock.get = asyncio.coroutine(lambda key: None) if False else lambda key: _async_none()
        redis_mock.setex = lambda *a, **kw: _async_none()
        redis_mock.keys = lambda pattern: _async_return([])
        redis_mock.delete = lambda *a: _async_none()
        redis_mock.ping = lambda: _async_none()
        yield mock


async def _async_none():
    return None


async def _async_return(val):
    return val

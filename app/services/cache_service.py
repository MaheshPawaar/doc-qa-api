import hashlib
import json
from uuid import UUID

import redis.asyncio as aioredis

from app.config import settings

_client: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _client
    if _client is None:
        _client = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _client


def _qa_key(question: str, collection_id: UUID | None, doc_ids: list[UUID], top_k: int) -> str:
    raw = f"{question}:{collection_id}:{sorted(str(d) for d in doc_ids)}:{top_k}"
    digest = hashlib.sha256(raw.encode()).hexdigest()
    return f"qa:{digest}"


async def get_cached_answer(
    question: str,
    collection_id: UUID | None,
    doc_ids: list[UUID],
    top_k: int,
) -> dict | None:
    key = _qa_key(question, collection_id, doc_ids, top_k)
    value = await get_redis().get(key)
    return json.loads(value) if value else None


async def set_cached_answer(
    question: str,
    collection_id: UUID | None,
    doc_ids: list[UUID],
    top_k: int,
    answer: dict,
) -> None:
    key = _qa_key(question, collection_id, doc_ids, top_k)
    await get_redis().setex(key, settings.cache_ttl_qa, json.dumps(answer))


async def invalidate_collection_cache(collection_id: UUID) -> None:
    redis = get_redis()
    keys = await redis.keys("qa:*")
    if keys:
        await redis.delete(*keys)

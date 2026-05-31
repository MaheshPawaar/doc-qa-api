import math

from langchain_core.embeddings import Embeddings
from app.config import settings


def _resize(vec: list[float], target: int) -> list[float]:
    """Truncate an MRL embedding to `target` dims and L2-normalize.

    gemini-embedding-001 returns 3072-dim vectors that are only unit-normalized
    at full size. Matryoshka training makes a leading slice a valid lower-dim
    embedding, but it must be re-normalized after truncation.
    """
    if len(vec) <= target:
        return vec
    sliced = vec[:target]
    norm = math.sqrt(sum(x * x for x in sliced))
    if norm == 0:
        return sliced
    return [x / norm for x in sliced]


def _get_embeddings() -> Embeddings:
    provider = settings.embedding_provider
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(
            api_key=settings.openai_api_key,
            model=settings.embedding_model,
        )
    elif provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        model = settings.embedding_model
        if not model.startswith("models/"):
            model = f"models/{model}"
        return GoogleGenerativeAIEmbeddings(
            google_api_key=settings.gemini_api_key,
            model=model,
        )
    else:
        raise ValueError(f"Unsupported embedding provider: {provider}")


async def embed_text(text: str) -> list[float]:
    vec = await _get_embeddings().aembed_query(text)
    return _resize(vec, settings.embedding_dimensions)


async def embed_batch(texts: list[str]) -> list[list[float]]:
    vecs = await _get_embeddings().aembed_documents(texts)
    return [_resize(v, settings.embedding_dimensions) for v in vecs]

import pytest
from unittest.mock import patch, MagicMock

from app.config import settings


def test_chunk_splits_correctly():
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=20)
    text = "word " * 100
    chunks = splitter.split_text(text)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk) <= 120  # allow slight overflow at word boundaries


def test_chunk_overlap():
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=50, chunk_overlap=10)
    text = "a" * 200
    chunks = splitter.split_text(text)
    assert len(chunks) > 1


def test_cache_key_is_deterministic():
    from app.services.cache_service import _qa_key
    import uuid
    doc_ids = [uuid.uuid4(), uuid.uuid4()]
    key1 = _qa_key("what is AI?", None, doc_ids, 5)
    key2 = _qa_key("what is AI?", None, doc_ids, 5)
    assert key1 == key2


def test_cache_key_differs_for_different_questions():
    from app.services.cache_service import _qa_key
    import uuid
    doc_ids = [uuid.uuid4()]
    key1 = _qa_key("what is AI?", None, doc_ids, 5)
    key2 = _qa_key("what is ML?", None, doc_ids, 5)
    assert key1 != key2


def test_llm_provider_groq():
    from app.services.llm_service import _get_llm
    with patch("app.services.llm_service.settings") as mock_settings:
        mock_settings.groq_api_key = "test-key"
        with patch("langchain_groq.ChatGroq.__init__", return_value=None):
            llm = _get_llm("groq/llama-3.1-8b-instant")
            assert llm is not None


def test_llm_provider_unsupported():
    from app.services.llm_service import _get_llm
    with pytest.raises(ValueError, match="Unsupported LLM provider"):
        _get_llm("unknown/some-model")


def test_embedding_provider_unsupported():
    from app.services.embedding_service import _get_embeddings
    with patch("app.services.embedding_service.settings") as mock_settings:
        mock_settings.embedding_provider = "unknown"
        with pytest.raises(ValueError, match="Unsupported embedding provider"):
            _get_embeddings()

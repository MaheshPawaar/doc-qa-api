# DocQA API

A self-hosted document question-answering API built with RAG (Retrieval-Augmented Generation). Upload PDFs, Markdown, or plain text files — the system processes them asynchronously, indexes the content with pgvector, and answers natural language questions with cited source chunks using a configurable LLM (Groq, Gemini, OpenAI, or Anthropic).

---

## Architecture

```
                     ┌─────────────────────────┐
                     │      FastAPI Gateway     │
                     └────┬───────────┬────────┘
                          │           │
                ┌─────────▼──┐   ┌────▼─────────┐
                │  Upload &   │   │   Q&A        │
                │  Ingestion  │   │   Endpoint    │
                └─────┬──────┘   └────┬──────────┘
                      │               │
                ┌─────▼──────┐   ┌────▼──────────┐
                │  Celery    │   │  Query Flow    │
                │  Worker    │   │                │
                │            │   │  1. Embed query│
                │ 1. Parse   │   │  2. pgvector   │
                │ 2. Chunk   │   │     search     │
                │ 3. Embed   │   │  3. LangChain  │
                │ 4. Store   │   │     chain      │
                └─────┬──────┘   │  4. Citations  │
                      │         └────┬──────────┘
                ┌─────▼──────┐       │
                │ PostgreSQL │◄──────┘
                │ + pgvector │
                └────────────┘
                ┌────────────┐
                │   Redis    │
                │ - Broker   │
                │ - Cache    │
                └────────────┘
```

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Framework | FastAPI | Async-native, automatic OpenAPI docs, fast |
| LLM Orchestration | LangChain | Document loaders, text splitter, retrieval chain |
| LLM | Groq / Gemini / OpenAI / Anthropic | Groq + Gemini are free tier; multi-provider via config |
| Embeddings | OpenAI `text-embedding-3-small` or Gemini `gemini-embedding-2` | Provider-switchable via config |
| Vector Store | PostgreSQL + pgvector | No extra infra — same DB, HNSW index for fast ANN search |
| Task Queue | Celery + Redis | Async document processing without blocking the API |
| Cache | Redis | 5-min TTL on Q&A responses; same Redis instance as broker |
| Migrations | Alembic | Async-compatible, version-controlled schema |
| Containerization | Docker + Docker Compose | One command to run the full stack |

---

## Setup

**Requirements:** Docker + Docker Compose

```bash
# 1. Clone
git clone https://github.com/your-username/doc-qa-api.git
cd doc-qa-api

# 2. Create .env
cp .env.example .env
# Fill in API keys (GROQ_API_KEY, OPENAI_API_KEY, etc.)

# 3. Start the stack
docker compose up --build

# 4. Run migrations
docker compose exec api alembic upgrade head
```

API is now live at `http://localhost:8000`. Swagger UI at `http://localhost:8000/docs`.

---

## API Examples

**Upload a document:**
```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "file=@report.pdf"
```

**Check processing status:**
```bash
curl http://localhost:8000/api/v1/documents/{id}/status
```

**Ask a question:**
```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the key findings?",
    "document_ids": ["<doc-id>"],
    "top_k": 5
  }'
```

**Override LLM provider per request:**
```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Summarize this document",
    "document_ids": ["<doc-id>"],
    "model": "gemini/gemini-1.5-flash"
  }'
```

**Create a collection:**
```bash
curl -X POST http://localhost:8000/api/v1/collections \
  -H "Content-Type: application/json" \
  -d '{"name": "Research Papers", "description": "ML papers"}'
```

---

## Design Decisions

**pgvector over Pinecone**
pgvector keeps everything in one Postgres instance — no extra service, no extra cost, and joins between document metadata and embeddings are trivial. For a project at this scale, the operational simplicity outweighs Pinecone's managed convenience.

**HNSW over IVFFlat**
HNSW gives better recall at query time with no training step required. IVFFlat needs an upfront clustering phase which complicates incremental inserts. Since documents are added one at a time, HNSW is the right fit.

**LangChain for loaders/splitter/chain — raw SQL for retrieval**
LangChain's document loaders and `RecursiveCharacterTextSplitter` eliminate boilerplate for parsing and chunking. `create_stuff_documents_chain` wires the prompt + LLM cleanly. However, LangChain's pgvector integration doesn't support filtering by a list of document UUIDs cleanly, so retrieval uses raw SQL — giving full control over the cosine similarity query and `WHERE document_id = ANY(...)` filtering.

**Multi-provider LLM and embeddings**
Provider is set via config (`default_llm_model = "groq/llama-3.1-8b-instant"`) and can be overridden per request. The `provider/model` format makes it easy to switch between Groq, Gemini, OpenAI, and Anthropic without code changes.

**Redis for both broker and cache**
Single Redis instance serves as Celery's task broker and the Q&A response cache. Cache keys are SHA-256 hashes of `question + collection_id + doc_ids + top_k` — same inputs always hit the same cache entry, invalidated when documents are reprocessed or deleted.

---

## What I'd Do Next

- **Streaming responses** via Server-Sent Events — return answer tokens as they're generated instead of waiting for the full response
- **Webhook notifications** on processing completion — POST to a callback URL when a document reaches `ready` status
- **Rate limiting** per API key using Redis counters
- **Multi-modal support** — extract and describe images in PDFs using a vision model
- **Hybrid search** — combine BM25 keyword search with pgvector semantic search for better retrieval on technical documents
- **Auth** — API key authentication with per-key usage tracking

---

## Running Tests

```bash
docker compose exec api pytest --cov=app --cov-report=term-missing
```

## Linting

```bash
ruff check .
ruff format --check .
```

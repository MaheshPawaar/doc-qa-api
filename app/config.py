from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://docqa:docqa@localhost:5432/docqa"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # LLM providers — set only the ones you use
    groq_api_key: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # Default LLM (provider/model-name format)
    default_llm_model: str = "groq/llama-3.1-8b-instant"

    # Embeddings
    # Providers: "openai" (text-embedding-3-small, 1536-dim)
    #            "gemini" (text-embedding-004, 768-dim)
    embedding_provider: str = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768

    # Document processing
    chunk_size: int = 800
    chunk_overlap: int = 200
    embedding_batch_size: int = 100

    # Storage
    upload_dir: str = "/tmp/docqa/uploads"

    # Cache TTLs (seconds) — from requirements doc
    cache_ttl_qa: int = 300
    cache_ttl_doc_status: int = 60
    cache_ttl_collection_stats: int = 120

    # App
    app_env: str = "development"
    log_level: str = "INFO"


settings = Settings()

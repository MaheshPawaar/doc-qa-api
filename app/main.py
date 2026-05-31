from fastapi import FastAPI

from app.api.v1.ask import router as ask_router
from app.api.v1.collections import router as collections_router
from app.api.v1.documents import router as documents_router
from app.api.v1.health import router as health_router

app = FastAPI(
    title="DocQA API",
    description="Upload documents, ask questions, get answers with citations.",
    version="0.1.0",
)

app.include_router(documents_router, prefix="/api/v1")
app.include_router(collections_router, prefix="/api/v1")
app.include_router(ask_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {"status": "ok"}

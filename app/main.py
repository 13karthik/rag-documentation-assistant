"""FastAPI application entry point with lifespan management."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import settings
from app.rag.ingestion import ingest_documents
from app.rag.vectorstore import get_collection_count

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown logic."""
    # -----------------------------------------------------------------------
    # Startup
    # -----------------------------------------------------------------------
    logger.info("=" * 60)
    logger.info("RAG Technical Documentation Assistant — starting up")
    logger.info("  LLM provider  : %s", settings.LLM_PROVIDER)
    logger.info("  Embedding model: %s", settings.EMBEDDING_MODEL)
    logger.info("  Chroma path   : %s", settings.CHROMA_DB_PATH)
    logger.info("=" * 60)

    # Ensure data directory exists for feedback storage
    Path(settings.FEEDBACK_FILE).parent.mkdir(parents=True, exist_ok=True)

    # Auto-ingest docs if the vector store is empty
    count = get_collection_count()
    if count == 0:
        logger.info("Vector store is empty — ingesting documents from %s …", settings.DOCS_PATH)
        total = ingest_documents(settings.DOCS_PATH)
        logger.info("Startup ingestion complete: %d chunks stored.", total)
    else:
        logger.info("Vector store already contains %d chunks — skipping ingestion.", count)

    yield

    # -----------------------------------------------------------------------
    # Shutdown
    # -----------------------------------------------------------------------
    logger.info("Shutting down RAG assistant.")


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="RAG Technical Documentation Assistant",
    description=(
        "A self-corrective Retrieval-Augmented Generation (RAG) system "
        "powered by LangGraph, ChromaDB, and your choice of LLM (Gemini / Groq). "
        "Answers questions about FastAPI, LangGraph, and Pydantic documentation."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow all origins for development; restrict in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


# ---------------------------------------------------------------------------
# Dev server entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )

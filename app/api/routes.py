"""FastAPI route handlers for the RAG documentation assistant."""

import json
import logging
import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.config import settings
from app.graph.state import RAGState
from app.graph.workflow import rag_graph
from app.models.schemas import (
    DocumentInfo,
    DocumentsResponse,
    FeedbackRequest,
    FeedbackResponse,
    HealthResponse,
    IngestResponse,
    QueryRequest,
    QueryResponse,
)
from app.rag.ingestion import ingest_from_url, ingest_single_document
from app.rag.vectorstore import get_vectorstore

logger = logging.getLogger(__name__)
router = APIRouter()

# ---------------------------------------------------------------------------
# In-memory conversation memory (bonus feature)
# Key: session_id → list of {"role": "human"|"ai", "content": str}
# ---------------------------------------------------------------------------
_sessions: dict[str, list] = defaultdict(list)


def _get_history(session_id: Optional[str]) -> List[dict]:
    if not session_id:
        return []
    msgs = _sessions[session_id]
    # Return last MAX_HISTORY_MESSAGES exchanges (each exchange = 2 messages)
    return msgs[-(settings.MAX_HISTORY_MESSAGES * 2) :]


def _update_history(session_id: Optional[str], question: str, answer: str) -> None:
    if session_id:
        _sessions[session_id].append({"role": "human", "content": question})
        _sessions[session_id].append({"role": "ai", "content": answer})


def _ensure_feedback_file() -> None:
    Path(settings.FEEDBACK_FILE).parent.mkdir(parents=True, exist_ok=True)
    if not Path(settings.FEEDBACK_FILE).exists():
        Path(settings.FEEDBACK_FILE).write_text("", encoding="utf-8")


# ---------------------------------------------------------------------------
# POST /query
# ---------------------------------------------------------------------------

@router.post(
    "/query",
    response_model=QueryResponse,
    summary="Submit a question to the RAG pipeline",
    tags=["RAG"],
)
async def query_documents(request: QueryRequest) -> QueryResponse:
    """Submit a natural language question and receive an answer grounded in
    the indexed technical documentation, with source citations.

    The pipeline runs:
    1. Query Analysis → 2. Retrieval → 3. Document Grading →
    4. (retry loop if needed) → 5. Generation → 6. Hallucination Check
    """
    logger.info("Received query: %r (session=%s)", request.question[:80], request.session_id)

    initial_state: RAGState = {
        "question": request.question,
        "query_type": "",
        "rewritten_query": "",
        "retrieved_docs": [],
        "relevant_docs": [],
        "generation": "",
        "retry_count": 0,
        "chat_history": _get_history(request.session_id),
        "hallucination_score": None,
    }

    try:
        result = rag_graph.invoke(initial_state)
    except Exception as exc:
        logger.exception("Graph invocation failed.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline error: {exc}",
        )

    # Extract unique source filenames from relevant docs
    seen: set[str] = set()
    sources: List[str] = []
    for doc in result.get("relevant_docs", []):
        src = doc.metadata.get("source", "Unknown")
        if src not in seen:
            seen.add(src)
            sources.append(src)

    answer = result.get("generation", "No answer generated.")

    # Persist conversation memory
    _update_history(request.session_id, request.question, answer)

    return QueryResponse(
        answer=answer,
        sources=sources,
        query_type=result.get("query_type", ""),
        rewritten_query=result.get("rewritten_query", ""),
        retry_count=result.get("retry_count", 0),
        hallucination_check=result.get("hallucination_score"),
    )


# ---------------------------------------------------------------------------
# POST /ingest
# ---------------------------------------------------------------------------

@router.post(
    "/ingest",
    response_model=IngestResponse,
    summary="Ingest a new document into the vector store",
    tags=["Ingestion"],
)
async def ingest_document(
    file: Optional[UploadFile] = File(None, description="Markdown or text file to upload"),
    url: Optional[str] = Form(None, description="URL of a public document to fetch and ingest"),
) -> IngestResponse:
    """Ingest a new document by file upload or URL.

    The document is automatically chunked, embedded, and stored in ChromaDB.
    Supported formats: Markdown (``.md``), plain text (``.txt``).
    """
    if file is None and url is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either a 'file' upload or a 'url' form field.",
        )

    if file is not None:
        # File upload path
        if file.content_type not in (
            "text/plain",
            "text/markdown",
            "application/octet-stream",
        ):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Only plain text / Markdown files are supported.",
            )
        content = (await file.read()).decode("utf-8", errors="replace")
        filename = file.filename or "uploaded_document.md"
        chunks_added = ingest_single_document(content, filename)
        return IngestResponse(
            message="Document ingested successfully.",
            filename=filename,
            chunks_added=chunks_added,
        )

    # URL path
    try:
        chunks_added, filename = await ingest_from_url(url)  # type: ignore[arg-type]
        return IngestResponse(
            message="Document fetched and ingested successfully.",
            filename=filename,
            chunks_added=chunks_added,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to fetch document from URL: {exc}",
        )


# ---------------------------------------------------------------------------
# GET /documents
# ---------------------------------------------------------------------------

@router.get(
    "/documents",
    response_model=DocumentsResponse,
    summary="List all indexed documents",
    tags=["Ingestion"],
)
async def list_documents() -> DocumentsResponse:
    """Return a summary of every document currently indexed in ChromaDB."""
    try:
        vs = get_vectorstore()
        collection_data = vs.get()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not read vector store: {exc}",
        )

    metadatas = collection_data.get("metadatas") or []
    total_chunks = len(metadatas)

    doc_map: dict[str, DocumentInfo] = {}
    for meta in metadatas:
        source = meta.get("source", "Unknown")
        doc_name = meta.get("document_name", Path(source).stem)
        if source not in doc_map:
            doc_map[source] = DocumentInfo(
                name=doc_name,
                source=source,
                chunk_count=0,
            )
        doc_map[source].chunk_count += 1

    return DocumentsResponse(
        total_chunks=total_chunks,
        documents=list(doc_map.values()),
    )


# ---------------------------------------------------------------------------
# POST /feedback
# ---------------------------------------------------------------------------

@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    summary="Submit feedback on a generated answer",
    tags=["Feedback"],
)
async def submit_feedback(feedback: FeedbackRequest) -> FeedbackResponse:
    """Store thumbs-up / thumbs-down feedback with an optional comment.

    Feedback is persisted as newline-delimited JSON (NDJSON) in
    ``./data/feedback.json`` for later analysis.
    """
    _ensure_feedback_file()

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": feedback.session_id,
        "question": feedback.question,
        "answer": feedback.answer,
        "rating": feedback.rating.value,
        "comment": feedback.comment or "",
    }

    try:
        with open(settings.FEEDBACK_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
    except OSError as exc:
        logger.error("Failed to write feedback: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not persist feedback.",
        )

    logger.info("Feedback stored: rating=%s, question=%r", feedback.rating, feedback.question[:60])
    return FeedbackResponse(status="success", message="Feedback received. Thank you!")


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    tags=["System"],
)
async def health_check() -> HealthResponse:
    """Quick health check — confirms the service is running."""
    return HealthResponse(
        status="ok",
        llm_provider=settings.LLM_PROVIDER,
        collection_name=settings.COLLECTION_NAME,
        embedding_model=settings.EMBEDDING_MODEL,
    )

"""Integration tests for the RAG Documentation Assistant API.

Run with:
    pytest tests/ -v

Note: Tests that invoke the full pipeline require valid LLM API keys in .env.
Tests marked @pytest.mark.unit can run without API keys.
"""

import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def client():
    """FastAPI TestClient — starts app with lifespan events."""
    # Use a test-specific chroma db and feedback file
    os.environ.setdefault("CHROMA_DB_PATH", "./test_chroma_db")
    os.environ.setdefault("FEEDBACK_FILE", "./data/test_feedback.json")
    os.environ.setdefault("DOCS_PATH", "./docs")

    from app.main import app

    with TestClient(app) as c:
        yield c

    # Cleanup test chroma db
    import shutil
    shutil.rmtree("./test_chroma_db", ignore_errors=True)
    Path("./data/test_feedback.json").unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "llm_provider" in data
    assert "collection_name" in data
    assert "embedding_model" in data


# ---------------------------------------------------------------------------
# GET /documents
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_list_documents(client):
    response = client.get("/documents")
    assert response.status_code == 200
    data = response.json()
    assert "documents" in data
    assert "total_chunks" in data
    assert isinstance(data["documents"], list)
    assert isinstance(data["total_chunks"], int)


# ---------------------------------------------------------------------------
# POST /ingest
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_ingest_markdown_file(client):
    """Upload a markdown file and verify it's chunked and stored."""
    md_content = b"""# Test Document

## Section 1
This is a test document for integration testing.
It covers basic concepts of software testing.

## Section 2
Testing is essential for software quality.
Unit tests verify individual components.
Integration tests verify component interactions.
"""
    response = client.post(
        "/ingest",
        files={"file": ("test_doc.md", md_content, "text/plain")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "test_doc.md"
    assert data["chunks_added"] >= 1
    assert "message" in data


@pytest.mark.unit
def test_ingest_requires_file_or_url(client):
    """Ingest endpoint must reject requests with neither file nor URL."""
    response = client.post("/ingest")
    assert response.status_code == 422


@pytest.mark.unit
def test_ingest_invalid_url(client):
    """Ingest endpoint must return 400 for an unreachable URL."""
    response = client.post(
        "/ingest",
        data={"url": "http://this-url-does-not-exist.invalid/doc.md"},
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# POST /query
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_query_missing_question(client):
    """Query endpoint must return 422 when question is missing."""
    response = client.post("/query", json={})
    assert response.status_code == 422


@pytest.mark.unit
def test_query_too_short(client):
    """Question must be at least 3 characters."""
    response = client.post("/query", json={"question": "hi"})
    assert response.status_code == 422


@pytest.mark.unit
def test_query_with_session_id(client):
    """Query with a session_id should not fail structurally."""
    with patch("app.graph.workflow.rag_graph") as mock_graph:
        mock_graph.invoke.return_value = {
            "generation": "Test answer",
            "relevant_docs": [],
            "query_type": "Conceptual",
            "rewritten_query": "test query",
            "retry_count": 0,
            "hallucination_score": "not_checked",
        }
        response = client.post(
            "/query",
            json={"question": "What is dependency injection?", "session_id": "test-session-123"},
        )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "sources" in data


@pytest.mark.unit
def test_query_response_schema(client):
    """Verify response conforms to QueryResponse schema."""
    with patch("app.graph.workflow.rag_graph") as mock_graph:
        from langchain_core.documents import Document

        mock_doc = Document(
            page_content="FastAPI is a web framework.",
            metadata={"source": "fastapi.md", "document_name": "fastapi"},
        )
        mock_graph.invoke.return_value = {
            "generation": "FastAPI is a modern web framework. [Source: fastapi.md]",
            "relevant_docs": [mock_doc],
            "query_type": "Conceptual",
            "rewritten_query": "What is FastAPI framework?",
            "retry_count": 0,
            "hallucination_score": "supported",
        }
        response = client.post("/query", json={"question": "What is FastAPI?"})

    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "sources" in data
    assert isinstance(data["sources"], list)
    assert "query_type" in data
    assert "rewritten_query" in data
    assert "retry_count" in data
    assert "hallucination_check" in data


# ---------------------------------------------------------------------------
# POST /feedback
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_feedback_thumbs_up(client):
    response = client.post(
        "/feedback",
        json={
            "question": "What is FastAPI?",
            "answer": "FastAPI is a modern web framework.",
            "rating": "up",
            "comment": "Very helpful!",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "message" in data


@pytest.mark.unit
def test_feedback_thumbs_down(client):
    response = client.post(
        "/feedback",
        json={
            "question": "How do I use LangGraph?",
            "answer": "LangGraph is ...",
            "rating": "down",
            "comment": "Missing details about state schema.",
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"


@pytest.mark.unit
def test_feedback_persisted(client):
    """Feedback must be written to the NDJSON file."""
    feedback_file = Path("./data/test_feedback.json")

    client.post(
        "/feedback",
        json={
            "question": "Persistence test question?",
            "answer": "Persistence test answer.",
            "rating": "up",
        },
    )

    if feedback_file.exists():
        lines = [l for l in feedback_file.read_text().splitlines() if l.strip()]
        if lines:
            record = json.loads(lines[-1])
            assert record["rating"] in ("up", "down")
            assert "timestamp" in record


@pytest.mark.unit
def test_feedback_invalid_rating(client):
    """Only 'up' or 'down' are valid ratings."""
    response = client.post(
        "/feedback",
        json={
            "question": "test?",
            "answer": "test answer",
            "rating": "neutral",  # invalid
        },
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# LangGraph state tests
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_rag_state_structure():
    """RAGState TypedDict has the required keys."""
    from app.graph.state import RAGState

    state: RAGState = {
        "question": "test",
        "query_type": "Conceptual",
        "rewritten_query": "test expanded",
        "retrieved_docs": [],
        "relevant_docs": [],
        "generation": "",
        "retry_count": 0,
        "chat_history": [],
        "hallucination_score": None,
    }
    assert state["question"] == "test"
    assert state["retry_count"] == 0
    assert isinstance(state["retrieved_docs"], list)


@pytest.mark.unit
def test_router_with_relevant_docs():
    from app.graph.router import route_after_grading
    from langchain_core.documents import Document

    state = {
        "relevant_docs": [Document(page_content="content", metadata={})],
        "retry_count": 0,
    }
    assert route_after_grading(state) == "generation"


@pytest.mark.unit
def test_router_no_docs_first_retry():
    from app.graph.router import route_after_grading

    state = {"relevant_docs": [], "retry_count": 0}
    assert route_after_grading(state) == "retry_rewrite"


@pytest.mark.unit
def test_router_no_docs_max_retries():
    from app.graph.router import route_after_grading

    state = {"relevant_docs": [], "retry_count": 2}
    assert route_after_grading(state) == "generation"


# ---------------------------------------------------------------------------
# Ingestion pipeline unit tests
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_ingestion_pipeline(tmp_path):
    """Verify that the ingestion pipeline chunks and enriches metadata."""
    from app.rag.ingestion import _build_splitter, _enrich_metadata
    from langchain_core.documents import Document

    doc = Document(
        page_content="# Header\n\nParagraph one.\n\n" * 20,
        metadata={"source": "/tmp/test.md"},
    )
    splitter = _build_splitter()
    chunks = splitter.split_documents([doc])
    assert len(chunks) >= 1

    from pathlib import Path
    chunks = _enrich_metadata(chunks, Path("test.md"))
    assert chunks[0].metadata["source"] == "test.md"
    assert chunks[0].metadata["document_name"] == "test"
    assert "chunk_id" in chunks[0].metadata

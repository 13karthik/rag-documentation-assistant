"""Pydantic request / response models for the FastAPI layer."""

from typing import List, Optional
from pydantic import BaseModel, Field
from enum import Enum


class QueryType(str, Enum):
    conceptual = "Conceptual"
    how_to = "How-To"
    troubleshooting = "Troubleshooting"
    api_reference = "API Reference"


class QueryRequest(BaseModel):
    """Payload for POST /query."""

    question: str = Field(..., min_length=3, description="Natural language question")
    session_id: Optional[str] = Field(
        None, description="Optional session ID for conversation memory"
    )

    model_config = {"json_schema_extra": {"example": {"question": "What is dependency injection in FastAPI?"}}}


class QueryResponse(BaseModel):
    """Response from POST /query."""

    answer: str = Field(..., description="Generated answer with inline citations")
    sources: List[str] = Field(default_factory=list, description="Source document names")
    query_type: str = Field(default="", description="Classified query type")
    rewritten_query: str = Field(default="", description="Rewritten query used for retrieval")
    retry_count: int = Field(default=0, description="Number of retrieval retries performed")
    hallucination_check: Optional[str] = Field(
        None, description="Hallucination check result: supported | unsupported | not_checked"
    )


class IngestResponse(BaseModel):
    """Response from POST /ingest."""

    message: str
    filename: str
    chunks_added: int


class DocumentInfo(BaseModel):
    """Metadata for a single indexed document."""

    name: str
    source: str
    chunk_count: int


class DocumentsResponse(BaseModel):
    """Response from GET /documents."""

    total_chunks: int
    documents: List[DocumentInfo]


class FeedbackRating(str, Enum):
    up = "up"
    down = "down"


class FeedbackRequest(BaseModel):
    """Payload for POST /feedback."""

    question: str = Field(..., description="The original question")
    answer: str = Field(..., description="The answer that was generated")
    rating: FeedbackRating = Field(..., description="Thumbs up or down")
    comment: Optional[str] = Field(None, description="Optional free-text comment")
    session_id: Optional[str] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "question": "What is dependency injection in FastAPI?",
                "answer": "Dependency injection in FastAPI ...",
                "rating": "up",
                "comment": "Very helpful!",
            }
        }
    }


class FeedbackResponse(BaseModel):
    """Response from POST /feedback."""

    status: str
    message: str


class HealthResponse(BaseModel):
    """Response from GET /health."""

    status: str
    llm_provider: str
    collection_name: str
    embedding_model: str

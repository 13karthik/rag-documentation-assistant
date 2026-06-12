"""LangGraph state schema for the RAG workflow."""

from typing import List, Optional
from typing_extensions import TypedDict
from langchain_core.documents import Document


class RAGState(TypedDict):
    """Shared state passed between every node in the LangGraph workflow.

    Fields
    ------
    question        : The original user question (never mutated).
    query_type      : Classification: Conceptual | How-To | Troubleshooting | API Reference.
    rewritten_query : Query rewritten by the analysis node for better retrieval.
    retrieved_docs  : Raw top-k chunks returned by the retriever.
    relevant_docs   : Subset of retrieved_docs graded as relevant by the grading node.
    generation      : Final LLM-generated answer with inline citations.
    retry_count     : Number of retrieval retries performed (capped at MAX_RETRIES).
    chat_history    : Last N message pairs for conversation memory (bonus feature).
    hallucination_score : Result of the hallucination-check node: supported | unsupported | not_checked.
    """

    question: str
    query_type: str
    rewritten_query: str
    retrieved_docs: List[Document]
    relevant_docs: List[Document]
    generation: str
    retry_count: int
    chat_history: List[dict]
    hallucination_score: Optional[str]

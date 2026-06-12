"""Assembles and compiles the LangGraph StateGraph for the RAG pipeline."""

import logging

from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    document_grading_node,
    generation_node,
    hallucination_check_node,
    query_analysis_node,
    retrieval_node,
    retry_rewrite_node,
)
from app.graph.router import route_after_grading
from app.graph.state import RAGState

logger = logging.getLogger(__name__)


def build_workflow():
    """Build and compile the self-corrective RAG StateGraph.

    Graph topology
    --------------
    START
      │
      ▼
    query_analysis        ← Rewrites query, classifies type
      │
      ▼
    retrieval             ← Top-k similarity search in ChromaDB
      │
      ▼
    document_grading      ← LLM grades each chunk relevant/irrelevant
      │
      ▼  (conditional edge)
      ├─ relevant found ──────────────────────────────▶ generation
      │                                                      │
      ├─ none found, retries left ──▶ retry_rewrite ──▶ retrieval (loop)
      │
      └─ none found, retries done ───────────────────▶ generation
                                                            │
                                                            ▼
                                                   hallucination_check
                                                            │
                                                            ▼
                                                           END

    Returns
    -------
    CompiledGraph
        A compiled LangGraph application ready to be invoked.
    """
    graph = StateGraph(RAGState)

    # -----------------------------------------------------------------------
    # Register nodes
    # -----------------------------------------------------------------------
    graph.add_node("query_analysis", query_analysis_node)
    graph.add_node("retrieval", retrieval_node)
    graph.add_node("document_grading", document_grading_node)
    graph.add_node("retry_rewrite", retry_rewrite_node)
    graph.add_node("generation", generation_node)
    graph.add_node("hallucination_check", hallucination_check_node)

    # -----------------------------------------------------------------------
    # Static edges
    # -----------------------------------------------------------------------
    graph.add_edge(START, "query_analysis")
    graph.add_edge("query_analysis", "retrieval")
    graph.add_edge("retrieval", "document_grading")
    graph.add_edge("retry_rewrite", "retrieval")      # loop back after rewrite
    graph.add_edge("generation", "hallucination_check")
    graph.add_edge("hallucination_check", END)

    # -----------------------------------------------------------------------
    # Conditional edge after grading
    # -----------------------------------------------------------------------
    graph.add_conditional_edges(
        "document_grading",
        route_after_grading,
        {
            "generation": "generation",
            "retry_rewrite": "retry_rewrite",
        },
    )

    compiled = graph.compile()
    logger.info("RAG workflow compiled successfully.")
    return compiled


# Module-level singleton — compiled once on import, reused across requests.
rag_graph = build_workflow()

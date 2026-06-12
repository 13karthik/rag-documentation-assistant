"""Conditional routing logic for the LangGraph workflow."""

import logging

from app.config import settings
from app.graph.state import RAGState

logger = logging.getLogger(__name__)


def route_after_grading(state: RAGState) -> str:
    """Decide the next node after document grading.

    Decision tree
    -------------
    1. If any relevant documents were found → proceed to generation.
    2. If no relevant documents AND retries remain → rewrite query and re-retrieve.
    3. If no relevant documents AND retries exhausted → go to generation
       (generation_node handles the "I don't know" case internally).

    Returns
    -------
    str
        One of: ``"generation"`` | ``"retry_rewrite"``
    """
    relevant_docs = state.get("relevant_docs", [])
    retry_count = state.get("retry_count", 0)

    if relevant_docs:
        logger.info("Router: relevant docs found — routing to generation.")
        return "generation"

    if retry_count < settings.MAX_RETRIES:
        logger.info(
            "Router: no relevant docs, retry %d/%d — routing to retry_rewrite.",
            retry_count + 1,
            settings.MAX_RETRIES,
        )
        return "retry_rewrite"

    logger.info(
        "Router: no relevant docs after %d retries — routing to generation (I don't know).",
        retry_count,
    )
    return "generation"

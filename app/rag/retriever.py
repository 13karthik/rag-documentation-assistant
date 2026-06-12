"""Retriever factory — wraps ChromaDB with a LangChain-compatible interface."""

import logging
from typing import List

from langchain_core.documents import Document

from app.config import settings
from app.rag.vectorstore import get_vectorstore

logger = logging.getLogger(__name__)


def get_retriever():
    """Return a LangChain retriever configured for top-k similarity search."""
    vectorstore = get_vectorstore()
    return vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": settings.TOP_K_RETRIEVAL},
    )


def retrieve_documents(query: str) -> List[Document]:
    """Perform a similarity search and return the top-k most relevant chunks.

    Args:
        query: The search string (typically the rewritten query).

    Returns:
        List of Document objects with page_content and metadata.
    """
    try:
        retriever = get_retriever()
        docs = retriever.invoke(query)
        logger.info("Retrieved %d documents for query: %r", len(docs), query[:80])
        return docs
    except Exception as exc:
        logger.error("Retrieval failed: %s", exc)
        return []

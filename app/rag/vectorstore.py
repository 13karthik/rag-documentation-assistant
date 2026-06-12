"""ChromaDB persistent vector store — uses langchain-community integration."""

import logging

from langchain_community.vectorstores import Chroma

from app.config import settings
from app.rag.embeddings import get_embeddings

logger = logging.getLogger(__name__)


def get_vectorstore() -> Chroma:
    """Create a ChromaDB vector store backed by the configured persist directory.

    ChromaDB loads existing data from disk on each call, so this is safe
    to call multiple times without duplicating data.
    """
    embeddings = get_embeddings()
    return Chroma(
        collection_name=settings.COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=settings.CHROMA_DB_PATH,
    )


def get_collection_count() -> int:
    """Return total number of chunks stored in the vector store."""
    try:
        vs = get_vectorstore()
        return vs._collection.count()
    except Exception:
        return 0

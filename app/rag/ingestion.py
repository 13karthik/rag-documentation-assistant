"""Document ingestion pipeline: load → split → embed → store."""

import logging
import os
from pathlib import Path
from typing import List

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings
from app.rag.vectorstore import get_vectorstore

logger = logging.getLogger(__name__)

# Separators chosen to respect Markdown structure: split on headings first,
# then paragraphs, then lines, then words — preserving semantic boundaries.
_MARKDOWN_SEPARATORS = [
    "\n## ",
    "\n### ",
    "\n#### ",
    "\n\n",
    "\n",
    " ",
    "",
]


def _build_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        separators=_MARKDOWN_SEPARATORS,
        length_function=len,
    )


def _enrich_metadata(chunks: List[Document], source_path: Path) -> List[Document]:
    """Attach source, document_name, and chunk_id metadata to every chunk."""
    filename = source_path.name
    doc_name = source_path.stem
    for idx, chunk in enumerate(chunks):
        chunk.metadata["source"] = filename
        chunk.metadata["document_name"] = doc_name
        chunk.metadata["chunk_id"] = f"{doc_name}_{idx}"
    return chunks


def ingest_documents(docs_path: str = settings.DOCS_PATH) -> int:
    """Load all Markdown files from *docs_path*, chunk them, and store in ChromaDB.

    Chunking strategy
    -----------------
    * chunk_size=1000 characters — large enough to retain context while small
      enough to keep embeddings focused on a single topic.
    * chunk_overlap=200 characters — ensures continuity across chunk boundaries
      so that answers spanning two chunks are still retrievable.
    * Markdown-aware separators — heading boundaries are preferred split points,
      preventing headers from being orphaned from their content.

    Args:
        docs_path: Directory containing ``.md`` files to ingest.

    Returns:
        Total number of chunks stored.
    """
    path = Path(docs_path)
    if not path.exists():
        logger.warning("Docs path does not exist: %s", docs_path)
        return 0

    loader = DirectoryLoader(
        str(path),
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
        show_progress=False,
    )

    raw_docs = loader.load()
    if not raw_docs:
        logger.warning("No markdown files found in %s", docs_path)
        return 0

    splitter = _build_splitter()
    all_chunks: List[Document] = []

    for raw_doc in raw_docs:
        source_path = Path(raw_doc.metadata.get("source", "unknown.md"))
        chunks = splitter.split_documents([raw_doc])
        chunks = _enrich_metadata(chunks, source_path)
        all_chunks.extend(chunks)
        logger.info("  %s → %d chunks", source_path.name, len(chunks))

    vectorstore = get_vectorstore()
    vectorstore.add_documents(all_chunks)
    logger.info("Ingested %d total chunks from %d documents.", len(all_chunks), len(raw_docs))
    return len(all_chunks)


def ingest_single_document(content: str, filename: str) -> int:
    """Chunk and store a single document provided as a string.

    Args:
        content:  Raw text / Markdown content.
        filename: Logical filename used for metadata (e.g. ``"mylib.md"``).

    Returns:
        Number of chunks stored.
    """
    source_path = Path(filename)
    doc = Document(
        page_content=content,
        metadata={"source": filename, "document_name": source_path.stem},
    )

    splitter = _build_splitter()
    chunks = splitter.split_documents([doc])
    chunks = _enrich_metadata(chunks, source_path)

    vectorstore = get_vectorstore()
    vectorstore.add_documents(chunks)
    logger.info("Ingested single document '%s' → %d chunks.", filename, len(chunks))
    return len(chunks)


async def ingest_from_url(url: str) -> tuple[int, str]:
    """Fetch a document from *url* and ingest it.

    Args:
        url: HTTP/HTTPS URL to fetch.

    Returns:
        Tuple of (chunks_added, filename).

    Raises:
        httpx.HTTPStatusError: If the server returns a non-2xx status.
    """
    import httpx
    from urllib.parse import urlparse

    async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
        response = await client.get(url)
        response.raise_for_status()
        content = response.text

    parsed = urlparse(url)
    filename = Path(parsed.path).name or "web_document.md"
    if not filename.endswith((".md", ".txt", ".html")):
        filename += ".md"

    chunks = ingest_single_document(content, filename)
    return chunks, filename

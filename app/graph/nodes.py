"""All LangGraph node functions for the self-corrective RAG workflow.

Node execution order
--------------------
query_analysis → retrieval → document_grading
    ↓ (conditional)
    ├─ relevant found → generation → hallucination_check → END
    └─ none found, retries left → retry_rewrite → retrieval (loop)
    └─ none found, retries exhausted → generation ("I don't know") → hallucination_check → END
"""

import json
import logging
import re
import time
from typing import Any, Dict

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel

from app.config import settings
from app.graph.state import RAGState
from app.rag.retriever import retrieve_documents
from app.utils.prompts import (
    DOCUMENT_GRADING_PROMPT,
    GENERATION_PROMPT,
    HALLUCINATION_CHECK_PROMPT,
    QUERY_ANALYSIS_PROMPT,
    QUERY_REWRITE_PROMPT,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LLM factory — cached at module level to avoid re-instantiation per request
# ---------------------------------------------------------------------------
_llm_instance: BaseChatModel | None = None


def get_llm() -> BaseChatModel:
    """Return a cached LLM instance based on the configured provider."""
    global _llm_instance
    if _llm_instance is not None:
        return _llm_instance

    provider = settings.LLM_PROVIDER.lower()
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        _llm_instance = ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GEMINI_API_KEY,
            temperature=0.1,
            convert_system_message_to_human=True,
        )
        logger.info("Using Gemini LLM: %s", settings.GEMINI_MODEL)

    elif provider == "groq":
        from langchain_groq import ChatGroq

        _llm_instance = ChatGroq(
            model=settings.GROQ_MODEL,
            groq_api_key=settings.GROQ_API_KEY,
            temperature=0.1,
        )
        logger.info("Using Groq LLM: %s", settings.GROQ_MODEL)

    else:
        raise ValueError(f"Unsupported LLM_PROVIDER: {settings.LLM_PROVIDER!r}")

    return _llm_instance


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _invoke_with_retry(llm: BaseChatModel, prompt: str, max_retries: int = 3) -> Any:
    """Invoke LLM with exponential backoff on 429 rate-limit errors."""
    for attempt in range(max_retries):
        try:
            return llm.invoke(prompt)
        except Exception as exc:
            err = str(exc)
            if "429" in err or "RESOURCE_EXHAUSTED" in err or "rate" in err.lower():
                # Parse retry-after from error message if available
                delay_match = re.search(r"retry.*?(\d+(?:\.\d+)?)s", err, re.IGNORECASE)
                delay = float(delay_match.group(1)) if delay_match else (2 ** attempt) * 10
                logger.warning(
                    "Rate limited (attempt %d/%d) — waiting %.0fs before retry.",
                    attempt + 1, max_retries, delay,
                )
                time.sleep(min(delay, 60))
            else:
                raise
    return llm.invoke(prompt)


def _extract_json(text: str) -> Dict[str, Any]:
    """Robustly extract JSON from an LLM response that may include markdown fences."""
    # Strip markdown code fences if present
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if fenced:
        try:
            return json.loads(fenced.group(1))
        except json.JSONDecodeError:
            pass

    # Try raw parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting the first {...} block
    obj_match = re.search(r"\{[\s\S]*\}", text)
    if obj_match:
        try:
            return json.loads(obj_match.group())
        except json.JSONDecodeError:
            pass

    return {}


def _format_context(docs: list[Document]) -> str:
    """Build a context string that includes source attribution for each chunk."""
    parts = []
    for doc in docs:
        source = doc.metadata.get("source", "Unknown Source")
        parts.append(f"[Source: {source}]\n{doc.page_content}")
    return "\n\n---\n\n".join(parts)


def _format_chat_history(history: list[dict]) -> str:
    if not history:
        return "No prior conversation."
    lines = []
    for msg in history[-(settings.MAX_HISTORY_MESSAGES * 2) :]:
        role = "User" if msg.get("role") == "human" else "Assistant"
        lines.append(f"{role}: {msg.get('content', '')}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Node 1 — Query Analysis
# ---------------------------------------------------------------------------

def query_analysis_node(state: RAGState) -> Dict[str, Any]:
    """Rewrite the user question and classify its type.

    On the first pass (retry_count == 0) it runs full analysis via LLM JSON.
    This node is NOT called again on retries; the retry_rewrite_node handles
    subsequent query rewrites.
    """
    llm = get_llm()
    question = state["question"]

    prompt = QUERY_ANALYSIS_PROMPT.format(question=question)

    try:
        response = _invoke_with_retry(llm, prompt)
        result = _extract_json(response.content)
        rewritten_query = result.get("rewritten_query", question).strip()
        query_type = result.get("query_type", "Conceptual").strip()
    except Exception as exc:
        logger.warning("Query analysis LLM call failed (%s); using raw question.", exc)
        rewritten_query = question
        query_type = "Conceptual"

    logger.info(
        "Query analysis: type=%r, rewritten=%r", query_type, rewritten_query[:80]
    )
    return {
        "rewritten_query": rewritten_query,
        "query_type": query_type,
    }


# ---------------------------------------------------------------------------
# Node 2 — Retrieval
# ---------------------------------------------------------------------------

def retrieval_node(state: RAGState) -> Dict[str, Any]:
    """Retrieve top-k chunks from ChromaDB using the (rewritten) query."""
    query = state.get("rewritten_query") or state["question"]
    docs = retrieve_documents(query)
    logger.info("Retrieval returned %d chunks.", len(docs))
    return {"retrieved_docs": docs}


# ---------------------------------------------------------------------------
# Node 3 — Document Grading
# ---------------------------------------------------------------------------

def document_grading_node(state: RAGState) -> Dict[str, Any]:
    """Grade all retrieved chunks in a single LLM call (batch grading).

    Sends all chunks together and parses a JSON array of verdicts.
    This reduces grading from N LLM calls to exactly 1.
    """
    llm = get_llm()
    question = state["question"]
    retrieved_docs = state.get("retrieved_docs", [])

    if not retrieved_docs:
        logger.info("No documents to grade.")
        return {"relevant_docs": []}

    # Build numbered chunk list for the batch prompt
    chunks_text = "\n\n".join(
        f"[{i}] {doc.page_content[:800]}" for i, doc in enumerate(retrieved_docs)
    )
    prompt = DOCUMENT_GRADING_PROMPT.format(question=question, chunks=chunks_text)

    relevant_docs = []
    try:
        response = _invoke_with_retry(llm, prompt)
        verdicts = _extract_json(response.content)
        # verdicts may be a list directly or wrapped in a key
        if isinstance(verdicts, list):
            grade_list = verdicts
        elif isinstance(verdicts, dict):
            # Try common keys
            grade_list = verdicts.get("verdicts", verdicts.get("grades", verdicts.get("results", [])))
        else:
            grade_list = []

        graded_indices = set()
        for item in grade_list:
            if not isinstance(item, dict):
                continue
            idx = item.get("index")
            grade = str(item.get("grade", "")).lower()
            if idx is None or not (0 <= idx < len(retrieved_docs)):
                continue
            graded_indices.add(idx)
            if "relevant" in grade and "irrelevant" not in grade:
                relevant_docs.append(retrieved_docs[idx])
                logger.debug("  ✓ relevant [%d] — %s", idx, retrieved_docs[idx].metadata.get("source", "?"))
            else:
                logger.debug("  ✗ irrelevant [%d] — %s", idx, retrieved_docs[idx].metadata.get("source", "?"))

        # Fall back: include ungraded docs as relevant
        for i, doc in enumerate(retrieved_docs):
            if i not in graded_indices:
                relevant_docs.append(doc)
                logger.debug("  ? ungraded [%d] — included as relevant", i)

    except Exception as exc:
        logger.warning("Batch grading failed (%s); treating all docs as relevant.", exc)
        relevant_docs = list(retrieved_docs)

    logger.info("Grading complete: %d/%d chunks relevant.", len(relevant_docs), len(retrieved_docs))
    return {"relevant_docs": relevant_docs}


# ---------------------------------------------------------------------------
# Node 4 — Retry Rewrite (increments retry_count + rewrites query)
# ---------------------------------------------------------------------------

def retry_rewrite_node(state: RAGState) -> Dict[str, Any]:
    """Rewrite the query using a different angle and increment the retry counter.

    Called only when document grading returns zero relevant chunks and
    retry_count is still below MAX_RETRIES.
    """
    llm = get_llm()
    question = state["question"]
    previous_query = state.get("rewritten_query", question)
    query_type = state.get("query_type", "Conceptual")
    retry_count = state.get("retry_count", 0)

    prompt = QUERY_REWRITE_PROMPT.format(
        question=question,
        previous_query=previous_query,
        query_type=query_type,
    )

    try:
        response = _invoke_with_retry(llm, prompt)
        new_query = response.content.strip()
    except Exception as exc:
        logger.warning("Query rewrite failed (%s); using original question.", exc)
        new_query = question

    new_retry_count = retry_count + 1
    logger.info(
        "Retry %d/%d — new query: %r", new_retry_count, settings.MAX_RETRIES, new_query[:80]
    )
    return {
        "rewritten_query": new_query,
        "retry_count": new_retry_count,
        "retrieved_docs": [],
        "relevant_docs": [],
    }


# ---------------------------------------------------------------------------
# Node 5 — Generation
# ---------------------------------------------------------------------------

def generation_node(state: RAGState) -> Dict[str, Any]:
    """Generate the final answer grounded in the relevant documents.

    If no relevant documents exist (all retries exhausted), returns a
    graceful "I don't know" message instead of hallucinating.
    """
    relevant_docs = state.get("relevant_docs", [])
    question = state["question"]

    if not relevant_docs:
        logger.info("No relevant docs — returning 'I don't know' response.")
        answer = (
            "I don't know based on the available documentation. "
            "The retrieved documents did not contain relevant information to answer your question. "
            "Please try rephrasing, or ensure the relevant documentation has been ingested. "
            "This assistant covers FastAPI, LangGraph, and Pydantic."
        )
        return {"generation": answer}

    llm = get_llm()
    context = _format_context(relevant_docs)
    chat_history_str = _format_chat_history(state.get("chat_history", []))

    prompt = GENERATION_PROMPT.format(
        context=context,
        chat_history=chat_history_str,
        question=question,
    )

    try:
        response = _invoke_with_retry(llm, prompt)
        answer = response.content.strip()
    except Exception as exc:
        logger.error("Generation LLM call failed: %s", exc)
        answer = f"An error occurred while generating the answer: {exc}"

    logger.info("Generation complete (%d chars).", len(answer))
    return {"generation": answer}


# ---------------------------------------------------------------------------
# Bonus Node — Hallucination Check
# ---------------------------------------------------------------------------

def hallucination_check_node(state: RAGState) -> Dict[str, Any]:
    """Verify that the generated answer is grounded in the retrieved context.

    Inspired by Self-RAG. Returns 'supported', 'unsupported', or 'not_checked'.
    """
    relevant_docs = state.get("relevant_docs", [])
    generation = state.get("generation", "")

    if not relevant_docs or not generation:
        return {"hallucination_score": "not_checked"}

    llm = get_llm()
    context = _format_context(relevant_docs)

    prompt = HALLUCINATION_CHECK_PROMPT.format(context=context, answer=generation)

    try:
        response = _invoke_with_retry(llm, prompt)
        result_text = response.content.strip().lower()
        score = "supported" if result_text.startswith("supported") else "unsupported"
    except Exception as exc:
        logger.warning("Hallucination check failed (%s).", exc)
        score = "not_checked"

    logger.info("Hallucination check: %s", score)
    return {"hallucination_score": score}

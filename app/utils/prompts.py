"""All prompt templates used across the LangGraph workflow nodes."""

# ---------------------------------------------------------------------------
# Node 1 — Query Analysis
# ---------------------------------------------------------------------------
QUERY_ANALYSIS_PROMPT = """\
You are an expert technical query analyzer for a documentation search system.

Analyze the following user question and perform TWO tasks:

1. REWRITE the query to be more specific and searchable:
   - Expand abbreviations and acronyms
   - Add domain-specific terminology
   - Make implicit concepts explicit
   - Keep it concise (1-2 sentences)

2. CLASSIFY the query into exactly one of these categories:
   - Conceptual    : "What is X?", "How does X work?", "Explain X"
   - How-To        : "How do I do X?", "Steps to X", "Guide for X"
   - Troubleshooting: "Why is X failing?", "Fix X error", "X not working"
   - API Reference : "Parameters of X", "Return type of X", "Signature of X"

User Question: {question}

Respond ONLY with valid JSON (no markdown, no extra text):
{{
    "rewritten_query": "<expanded, searchable version of the query>",
    "query_type": "<Conceptual|How-To|Troubleshooting|API Reference>"
}}
"""

# ---------------------------------------------------------------------------
# Node 2 — Document Grading (batch: grades ALL chunks in a single LLM call)
# ---------------------------------------------------------------------------
DOCUMENT_GRADING_PROMPT = """\
You are a relevance grader for a technical documentation retrieval system.

Grade each document chunk as "relevant" or "irrelevant" for the user's question.

A chunk is RELEVANT if it:
- Directly answers the question, OR
- Provides important context, definitions, or examples needed to answer it

A chunk is IRRELEVANT if it discusses a completely different topic.

User Question: {question}

Document Chunks:
{chunks}

Respond ONLY with valid JSON — an array of verdicts in order:
[{{"index": 0, "grade": "relevant"}}, {{"index": 1, "grade": "irrelevant"}}, ...]
"""

# ---------------------------------------------------------------------------
# Node 3 — Answer Generation
# ---------------------------------------------------------------------------
GENERATION_PROMPT = """\
You are a precise technical documentation assistant. Your task is to answer the user's question using ONLY the information in the provided context documents.

STRICT RULES:
1. Base your answer EXCLUSIVELY on the context below — do not use prior knowledge
2. If the context is insufficient, explicitly state what is missing
3. Always cite sources inline using the format [Source: filename]
4. Structure your answer clearly with paragraphs or bullet points when appropriate
5. Be accurate, concise, and technically precise

---
CONTEXT DOCUMENTS:
{context}
---

CHAT HISTORY (for follow-up questions):
{chat_history}

USER QUESTION:
{question}

ANSWER (with inline citations):
"""

# ---------------------------------------------------------------------------
# Bonus Node — Hallucination Check
# ---------------------------------------------------------------------------
HALLUCINATION_CHECK_PROMPT = """\
You are a fact-verification specialist for AI-generated technical answers.

Your task: determine whether EVERY factual claim in the Generated Answer is explicitly supported by the provided Context Documents.

Context Documents:
---
{context}
---

Generated Answer:
---
{answer}
---

Instructions:
- If ALL claims are directly supported by the context → respond: supported
- If ANY claim is not found in the context or contradicts it → respond: unsupported — then briefly list the unsupported claims

Respond starting with either "supported" or "unsupported":
"""

# ---------------------------------------------------------------------------
# Retry — Query Rewrite (used in retry_rewrite_node)
# ---------------------------------------------------------------------------
QUERY_REWRITE_PROMPT = """\
A documentation search for the question below returned NO relevant results.

Original Question: {question}
Previous Search Query: {previous_query}
Query Type: {query_type}

Your task: rewrite the search query using a DIFFERENT angle or terminology to find relevant documentation.

Strategies to try:
- Use synonyms or alternative terminology
- Be more general or more specific
- Focus on a related concept that might lead to the answer
- Rephrase as a definition or explanation request

Return ONLY the new query string (no explanation, no quotes):
"""

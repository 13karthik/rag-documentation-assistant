# RAG Technical Documentation Assistant

> **Express Analytics — AI/ML Engineer Intern Assignment**
> Built by **Karthik ND**

A production-quality **Retrieval-Augmented Generation (RAG)** system built with **LangGraph**, **FastAPI**, and **ChromaDB**. It answers technical questions about FastAPI, LangGraph, and Pydantic documentation using a **self-corrective workflow** with hallucination checking and conversation memory.

---

## Architecture

### System Overview

```
User Question
      │
      ▼
 ┌──────────┐    POST /query
 │  FastAPI  │─────────────────────────────────────────────┐
 └──────────┘                                              │
                                                           ▼
                            ┌──────────────────────────────────────┐
                            │         LangGraph StateGraph          │
                            │                                       │
                            │  ┌─────────────────┐                 │
                            │  │  Query Analysis  │ ← rewrite +    │
                            │  │     Node 1       │   classify      │
                            │  └────────┬────────┘                 │
                            │           │                           │
                            │           ▼                           │
                            │  ┌─────────────────┐                 │
                            │  │   Retrieval      │ ← ChromaDB     │
                            │  │     Node 2       │   top-k=5      │
                            │  └────────┬────────┘                 │
                            │           │                           │
                            │           ▼                           │
                            │  ┌─────────────────┐                 │
                            │  │ Document Grading │ ← LLM grades   │
                            │  │     Node 3       │   all at once  │
                            │  └────────┬────────┘                 │
                            │           │                           │
                            │    ╔══════╧══════╗                   │
                            │    ║  Conditional ║                   │
                            │    ║    Router    ║                   │
                            │    ╚══════╤══════╝                   │
                            │           │                           │
                            │  ┌────────┴──────────┐               │
                            │  │                   │               │
                            │  ▼                   ▼               │
                            │ [relevant]    [no relevant]          │
                            │  │            retry_count < 2?       │
                            │  │            │          │            │
                            │  │         YES▼       NO▼            │
                            │  │      ┌──────────┐  │              │
                            │  │      │  Retry   │  │              │
                            │  │      │ Rewrite  │──┘              │
                            │  │      │  Node    │                  │
                            │  │      └────┬─────┘                 │
                            │  │           │ (loop back)            │
                            │  ▼           ▼                       │
                            │  ┌─────────────────┐                 │
                            │  │   Generation     │ ← grounded     │
                            │  │     Node 4       │   answer       │
                            │  └────────┬────────┘                 │
                            │           │                           │
                            │           ▼                           │
                            │  ┌─────────────────┐                 │
                            │  │  Hallucination   │ ← Self-RAG     │
                            │  │  Check (Bonus)   │   verification │
                            │  └────────┬────────┘                 │
                            │           │                           │
                            │          END                          │
                            └──────────────────────────────────────┘
                                         │
                                         ▼
                              Answer + Sources + Score
```

### LangGraph State Schema

```python
class RAGState(TypedDict):
    question: str           # Original user question
    query_type: str         # Conceptual / How-To / Troubleshooting / API Reference
    rewritten_query: str    # LLM-expanded query for better retrieval
    retrieved_docs: List[Document]   # Top-k chunks from ChromaDB
    relevant_docs: List[Document]    # Graded relevant subset
    generation: str         # Final answer
    retry_count: int        # Tracks retries (max 2)
    chat_history: List[dict]         # Conversation memory
    hallucination_score: Optional[str]  # supported / unsupported / not_checked
```

---

## Features

| Feature | Status |
|---|---|
| LangGraph 4-node self-corrective pipeline | ✅ |
| Query rewriting + classification | ✅ |
| ChromaDB vector store with local embeddings | ✅ |
| Batch document grading (1 LLM call for all docs) | ✅ |
| Conditional routing with retry loop (max 2 retries) | ✅ |
| Grounded answer generation with inline citations | ✅ |
| **Bonus:** Hallucination checker (Self-RAG) | ✅ |
| **Bonus:** Conversation memory per session | ✅ |
| **Bonus:** Streamlit UI with pipeline trace | ✅ |
| FastAPI endpoints: `/query` `/ingest` `/documents` `/feedback` | ✅ |
| Retry with exponential backoff on LLM rate limits | ✅ |

---

## Project Structure

```
assignment/
├── app/
│   ├── api/
│   │   └── routes.py          # FastAPI route handlers
│   ├── graph/
│   │   ├── nodes.py           # All 6 LangGraph node functions
│   │   ├── router.py          # Conditional routing logic
│   │   ├── state.py           # RAGState TypedDict schema
│   │   └── workflow.py        # StateGraph assembly + compilation
│   ├── models/
│   │   └── schemas.py         # Pydantic request/response models
│   ├── rag/
│   │   ├── embeddings.py      # HuggingFace sentence-transformers
│   │   ├── ingestion.py       # Document loading + chunking pipeline
│   │   ├── retriever.py       # ChromaDB similarity search
│   │   └── vectorstore.py     # ChromaDB client
│   ├── utils/
│   │   └── prompts.py         # All LLM prompt templates
│   ├── config.py              # Pydantic Settings (loads from .env)
│   └── main.py                # FastAPI app + lifespan startup
├── docs/
│   ├── fastapi.md             # FastAPI documentation corpus
│   ├── langgraph.md           # LangGraph documentation corpus
│   └── pydantic.md            # Pydantic v2 documentation corpus
├── tests/
│   └── test_api.py            # 15 pytest unit tests
├── streamlit_app.py           # Streamlit UI (Chat + Pipeline Trace + Knowledge Base)
├── requirements.txt
├── .env.example
├── START.bat                  # One-click start (Windows)
├── setup.bat                  # Environment setup
└── README.md
```

---

## Setup Instructions

### Prerequisites

- Python 3.10+
- A **Google Gemini API key** (free tier): [https://aistudio.google.com/apikey](https://aistudio.google.com/apikey)
- OR a **Groq API key** (free tier): [https://console.groq.com](https://console.groq.com)

### 1. Clone the Repository

```bash
git clone https://github.com/13karthik/rag-documentation-assistant.git
cd rag-documentation-assistant
```

### 2. Create Virtual Environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/Mac
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

> First run will download the `sentence-transformers/all-MiniLM-L6-v2` model (~90MB). Subsequent runs use the local cache.

### 4. Configure API Keys

Copy `.env.example` to `.env` and fill in your API key:

```ini
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

Or use Groq (generous free tier, high rate limits):

```ini
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

### 5. Run the Application

**Windows (one-click):**
```
Double-click START.bat
```

**Manual:**
```bash
# Terminal 1 — FastAPI backend
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2 — Streamlit UI
streamlit run streamlit_app.py --server.port 8502
```

Open:
- Streamlit UI: [http://localhost:8502](http://localhost:8502)
- API Docs (Swagger): [http://localhost:8000/docs](http://localhost:8000/docs)

---

## API Endpoints

### POST `/query` — Ask a Question

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is FastAPI and what are its main features?",
    "session_id": "my-session-123"
  }'
```

**Response:**
```json
{
  "answer": "FastAPI is a modern, fast web framework for building APIs with Python. Its main features include: **Fast** — comparable performance to NodeJS and Go [Source: fastapi.md]. **Automatic docs** — generates Swagger UI and ReDoc automatically [Source: fastapi.md]. **Type safety** — built on Pydantic for request/response validation [Source: fastapi.md].",
  "sources": ["fastapi.md"],
  "query_type": "Conceptual",
  "rewritten_query": "Explain FastAPI framework purpose and core features including performance, automatic documentation, and data validation",
  "retry_count": 0,
  "hallucination_check": "supported"
}
```

### POST `/ingest` — Add a Document

```bash
# Upload a file
curl -X POST http://localhost:8000/ingest \
  -F "file=@my_docs.md"

# Ingest from URL
curl -X POST http://localhost:8000/ingest \
  -F "url=https://raw.githubusercontent.com/tiangolo/fastapi/master/README.md"
```

**Response:**
```json
{
  "filename": "my_docs.md",
  "chunks_added": 12,
  "total_chunks": 61,
  "message": "Successfully ingested my_docs.md"
}
```

### GET `/documents` — List Indexed Documents

```bash
curl http://localhost:8000/documents
```

**Response:**
```json
{
  "total_chunks": 49,
  "documents": [
    {"name": "fastapi", "source": "fastapi.md", "chunk_count": 16},
    {"name": "langgraph", "source": "langgraph.md", "chunk_count": 16},
    {"name": "pydantic", "source": "pydantic.md", "chunk_count": 17}
  ]
}
```

### POST `/feedback` — Submit Feedback

```bash
curl -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is FastAPI?",
    "answer": "FastAPI is...",
    "rating": "thumbs_up",
    "comment": "Very accurate!",
    "session_id": "my-session-123"
  }'
```

### GET `/health` — Health Check

```bash
curl http://localhost:8000/health
```

---

## Design Decisions & Tradeoffs

### 1. Chunking Strategy

- **Chunk size:** 1000 characters with 200 overlap
- **Splitter:** `RecursiveCharacterTextSplitter` with Markdown-aware separators (`\n## `, `\n### `, `\n\n`, `\n`)
- **Why:** Markdown headers act as natural semantic boundaries for technical docs. Overlap ensures context is not lost at chunk boundaries.
- **Tradeoff:** Larger chunks = better context but higher LLM token cost. 1000 chars was chosen to balance this for a 5 RPM free-tier Gemini key.

### 2. Embedding Model

- **Model:** `sentence-transformers/all-MiniLM-L6-v2` (local, ~90MB, CPU)
- **Why:** Zero cost, no API key needed, fast inference, good quality for technical English text. The 384-dimension embeddings are compact and work well with ChromaDB.
- **Tradeoff:** Smaller than OpenAI `text-embedding-3-large` but sufficient for a focused technical corpus.

### 3. Batch Document Grading (Key Optimization)

Instead of grading each retrieved document with a separate LLM call (which would be N calls for N docs), all documents are graded in **a single batched LLM call**. This reduces LLM calls per query from `N+3` to exactly `4`:

```
Query Analysis (1) + Grading ALL docs (1) + Generation (1) + Hallucination Check (1) = 4 calls
```

- **Tradeoff:** Slightly less granular grading control, but dramatically lower latency and API usage.

### 4. Self-Corrective Loop

- The pipeline retries up to **2 times** when no relevant documents are found
- On each retry, the query is rewritten from a different angle using the `QUERY_REWRITE_PROMPT`
- After 2 failed retries, the system returns an honest "I don't know" response rather than hallucinating

### 5. LLM Provider Flexibility

- Supports both **Gemini** and **Groq** via a single `LLM_PROVIDER` env var
- The LLM instance is cached at module level (`_llm_instance`) — initialized once, reused across all requests
- All LLM calls use a **retry-after backoff** for 429 rate limit errors

### 6. ChromaDB Persistence

- Embeddings are persisted to `./chroma_db/` — survives server restarts
- On startup, if the collection is empty, documents are auto-ingested from `./docs/`
- `HF_HUB_OFFLINE=1` prevents HuggingFace network checks after the model is cached, making startup near-instant

---

## What I Would Improve With More Time

1. **Web Search Fallback** — Integrate Tavily or Serper when vector store has no results, instead of "I don't know"
2. **Async LangGraph execution** — Current pipeline is synchronous; async would improve throughput for concurrent users
3. **Persistent session memory** — Currently stored in-memory (lost on restart); Redis or a DB would fix this
4. **Better chunking** — Semantic/agentic chunking (e.g., using an LLM to decide where to split) instead of character-based splitting
5. **Evaluation pipeline** — RAGAS metrics (faithfulness, context precision, answer relevancy) for automated quality measurement
6. **Docker deployment** — Containerize both services for easy deployment

---

## Assumptions Made

- The corpus is small (3–5 technical docs) so full re-indexing on startup is acceptable
- Users ask questions about the pre-loaded docs (FastAPI, LangGraph, Pydantic)
- Free-tier Gemini API (`gemini-2.5-flash`) is sufficient for demo purposes
- Local CPU inference is acceptable for the embedding model (no GPU required)

---

## Tech Stack

| Component | Technology |
|---|---|
| LLM Orchestration | LangGraph (StateGraph) |
| LLM Provider | Google Gemini 2.5 Flash / Groq Llama |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (local) |
| Vector Store | ChromaDB (persistent, local) |
| API Framework | FastAPI + Uvicorn |
| UI | Streamlit |
| Configuration | Pydantic Settings |
| Testing | Pytest |

---

## Author

**Karthik ND**
Express Analytics — AI/ML Engineer Intern Assignment

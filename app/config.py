"""Application configuration loaded from environment variables / .env file."""

from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings object — all values can be overridden via .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ------------------------------------------------------------------
    # LLM
    # ------------------------------------------------------------------
    LLM_PROVIDER: Literal["gemini", "groq"] = "gemini"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # ------------------------------------------------------------------
    # Vector store
    # ------------------------------------------------------------------
    CHROMA_DB_PATH: str = "./chroma_db"
    COLLECTION_NAME: str = "technical_docs"

    # ------------------------------------------------------------------
    # Document ingestion
    # ------------------------------------------------------------------
    DOCS_PATH: str = "./docs"
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200

    # ------------------------------------------------------------------
    # RAG pipeline
    # ------------------------------------------------------------------
    TOP_K_RETRIEVAL: int = 5
    MAX_RETRIES: int = 2

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    FEEDBACK_FILE: str = "./data/feedback.json"
    MAX_HISTORY_MESSAGES: int = 5


settings = Settings()

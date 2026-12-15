"""
Shared RAG configuration for GovTech Legal RAG system.

All configurable values are read from environment variables so they can be
overridden per-deployment without code changes.  Import from here instead of
hard-coding defaults in individual modules.
"""

import os


class RAGConfig:
    """Centralised configuration — import values from this class."""

    # ── Qdrant ───────────────────────────────────────────────────────────
    QDRANT_URL: str = os.getenv("QDRANT_URL", "")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    COLLECTION_NAME: str = os.getenv(
        "QDRANT_COLLECTION_NAME", "kpk_local_govt_act_2013_st"
    )

    # ── Document identity ────────────────────────────────────────────────
    DOCUMENT_NAME: str = "Khyber Pakhtunkhwa Local Government Act, 2013"
    DOCUMENT_SHORT: str = "KPK Local Government Act 2013"

    # ── Retrieval ────────────────────────────────────────────────────────
    # Minimum combined hybrid score to keep a chunk.
    # Hybrid scores in this pipeline are typically in the 0.0–1.0 range
    # (after CE blending and domain bias).  0.20 is a conservative floor
    # that drops clearly irrelevant results while keeping partial matches.
    MIN_RELEVANCE_SCORE: float = float(
        os.getenv("RAG_MIN_RELEVANCE_SCORE", "0.20")
    )

    RETRIEVAL_TOP_K: int = int(os.getenv("RAGBOT_RETRIEVAL_TOP_K", "7"))
    MAX_CITATIONS: int = int(os.getenv("RAGBOT_MAX_CITATIONS", "4"))

    # ── Gemini ───────────────────────────────────────────────────────────
    # Lower temperature for document-grounded legal answers (less creative)
    LEGAL_QA_TEMPERATURE: float = float(
        os.getenv("GEMINI_LEGAL_QA_TEMPERATURE", "0.15")
    )
    LEGAL_QA_MAX_TOKENS: int = int(
        os.getenv("GEMINI_LEGAL_QA_MAX_TOKENS", "2000")
    )

    # ── Fallback responses ───────────────────────────────────────────────
    NOT_IN_DOCUMENT_RESPONSE: str = (
        "The provided Khyber Pakhtunkhwa Local Government Act, 2013 does not "
        "contain sufficient information to answer this question."
    )

    PARTIAL_ANSWER_SUFFIX: str = (
        "The document does not provide sufficient information about the "
        "remaining aspects of this question."
    )

    NO_RESULTS_RESPONSE: str = (
        "I could not find relevant information in the Khyber Pakhtunkhwa "
        "Local Government Act, 2013 for this query. Please try rephrasing "
        "your question or ask about topics covered in the Act."
    )

    # ── Debug ────────────────────────────────────────────────────────────
    DEBUG_RETRIEVAL: bool = os.getenv("RAG_DEBUG_RETRIEVAL", "").lower() in (
        "1", "true", "yes",
    )

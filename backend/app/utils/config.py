"""
Environment configuration loaded from .env file.
"""

import os
from dotenv import load_dotenv

load_dotenv()

APP_DIR = os.path.dirname(os.path.abspath(__file__))       # backend/app/utils
APP_ROOT = os.path.dirname(APP_DIR)                        # backend/app
BACKEND_DIR = os.path.dirname(APP_ROOT)                    # backend
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)                # project root

# --- Database ---------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fraud_investigation.db")

# --- Ollama / LLM -----------------------------------------------------------
# All agents and diagnostics use this single provider setting. Ollama stays the
# default so an unconfigured deployment behaves exactly as before.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower() or "ollama"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "180"))
# CPU-only inference is dominated by context prefill and model reloads. These
# defaults keep the 7B model resident and bound the context to what prompts use.
LLM_NUM_CTX = int(os.getenv("LLM_NUM_CTX", "1024"))
LLM_NUM_THREADS = int(os.getenv("LLM_NUM_THREADS", "8"))
LLM_KEEP_ALIVE = os.getenv("LLM_KEEP_ALIVE", "30m")
# Retries double the latency of an already CPU-bound 7B call. JSON repair in the
# provider handles the common truncation case, so one attempt is the default.
LLM_MAX_ATTEMPTS = int(os.getenv("LLM_MAX_ATTEMPTS", "1"))
# Investigations are deterministic by default: CPU-only 7B generation added 20+
# minutes and timeout failures without improving the evidence trail. LLM_MODE is
# the explicit control:
#   deterministic - no node invokes the model
#   hybrid        - only the final narrative may invoke the model
#   full          - pattern analysis and the narrative may invoke the model
# LLM_NARRATIVE_ENABLED=true is kept as a backward-compatible alias for hybrid.
LLM_NARRATIVE_ENABLED = os.getenv(
    "LLM_NARRATIVE_ENABLED", "false"
).strip().lower() in {"1", "true", "yes"}
LLM_MODES = ("deterministic", "hybrid", "full")
_configured_llm_mode = os.getenv("LLM_MODE", "").strip().lower()
if not _configured_llm_mode:
    _configured_llm_mode = "hybrid" if LLM_NARRATIVE_ENABLED else "deterministic"
LLM_MODE = (
    _configured_llm_mode if _configured_llm_mode in LLM_MODES else "deterministic"
)

# --- Embeddings -------------------------------------------------------------
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# --- ChromaDB ---------------------------------------------------------------
CHROMA_PERSIST_DIR = os.getenv(
    "CHROMA_PERSIST_DIR", os.path.join(BACKEND_DIR, "chroma_db")
)
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "fraud_knowledge")

# --- RAG settings -----------------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "600"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
TOP_K_RETRIEVAL = int(os.getenv("TOP_K_RETRIEVAL", "3"))
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
EXTERNAL_SEARCH_MIN_LOCAL_SCORE = float(
    os.getenv("EXTERNAL_SEARCH_MIN_LOCAL_SCORE", "0.45")
)
EXTERNAL_SEARCH_TIMEOUT_SECONDS = int(
    os.getenv("EXTERNAL_SEARCH_TIMEOUT_SECONDS", "15")
)

# --- Knowledge pack ----------------------------------------------------------
KNOWLEDGE_PACK_DIR = os.getenv(
    "KNOWLEDGE_PACK_DIR", os.path.join(PROJECT_ROOT, "knowledge_pack")
)

# --- Application -------------------------------------------------------------
# Durable LangGraph checkpoints live beside the primary SQLite database unless
# an explicit path is supplied. A separate file keeps graph-state writes isolated
# from the audit trail while still surviving process restarts.
CHECKPOINT_DB_PATH = os.getenv("CHECKPOINT_DB_PATH", "").strip()

APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", "8000"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

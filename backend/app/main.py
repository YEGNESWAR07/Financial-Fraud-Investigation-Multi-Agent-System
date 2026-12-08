"""
FastAPI application entry point.

Initializes the database and users, registers all API routers, and configures
CORS for the React frontend.
"""

from contextlib import asynccontextmanager
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ROUTERS
from app.database.init_db import init_database
from app.rag.embedder import warm_embedding_model
from app.utils.config import CORS_ORIGINS, LLM_MODEL
from app.utils.helpers import get_logger

logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logger.info("Starting Financial Fraud Investigation System...")
    init_database()
    logger.info("Database tables and default users verified.")
    # Load the local embedding model in the background so the first knowledge
    # search does not block the UI while the model is read from disk.
    threading.Thread(target=warm_embedding_model, name="embedding-warmup", daemon=True).start()
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="Financial Fraud Investigation Multi-Agent System",
    description=(
        "Evidence-grounded, human-controlled RAG and a deterministic "
        "multi-agent workflow for financial fraud investigation. All data is synthetic."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
)

for router in ROUTERS:
    app.include_router(router, prefix="/api")


@app.get("/health", tags=["System"])
def health_check():
    """Basic health check endpoint."""
    return {"status": "healthy", "service": "fraud-investigation-system"}


@app.get("/v1/models", tags=["System"], include_in_schema=False)
def openai_compatible_models():
    """Minimal model list for IDE/tooling that probes OpenAI-compatible paths.

    The application itself only uses the configured local Ollama model.
    """
    return {"object": "list", "data": [{"id": LLM_MODEL, "object": "model"}]}


@app.get("/api/nodes", tags=["System"])
def list_workflow_nodes():
    """Return the mandatory LangGraph node order for UI display."""
    return {
        "nodes": [
            "alert_intake",
            "entity_resolution",
            "policy_retrieval",
            "transaction_analysis",
            "pattern_analysis",
            "verifier",
            "evidence_summary",
            "analyst_review",
            "narrative",
        ]
    }

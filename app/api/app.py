"""
FastAPI application for the SAP MDG Intelligent Support Assistant.

The heavy objects (Sentence Transformer, FAISS index, knowledge records) are
built lazily on the first request rather than at import time, so a missing
index produces a readable error response instead of preventing uvicorn from
starting at all.
"""

from __future__ import annotations

import threading
import time
import traceback

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.services.recommendation_service import RecommendationService

app = FastAPI(
    title="SAP MDG Intelligent Support Assistant",
    description=(
        "Retrieval-Augmented Generation API for SAP Master Data Governance "
        "support ticket classification and resolution recommendation."
    ),
    version="1.1.0",
)

# The Streamlit dashboard calls this API server-side, but browser-based
# clients (and any other origin/port) need CORS enabled.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Lazy service initialisation
# ---------------------------------------------------------------------------

_service: RecommendationService | None = None
_service_error: str | None = None
_service_lock = threading.Lock()


def get_service() -> RecommendationService:
    """Build the recommendation service once, on first use.

    The lock matters because the endpoints are sync `def`, so FastAPI runs
    them in a threadpool: two concurrent first requests would otherwise each
    construct a RecommendationService and load the transformer and the FAISS
    index twice.

    A failure is NOT cached permanently. If the first request arrives before
    `python main.py` has been run, the next request retries — otherwise the
    server would report "degraded" forever and need a restart after the index
    was built.
    """
    global _service, _service_error

    if _service is not None:
        return _service

    with _service_lock:
        if _service is not None:  # another thread won the race
            return _service

        try:
            _service = RecommendationService()
            _service_error = None
        except Exception as exc:  # noqa: BLE001 - surfaced via the API
            _service_error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()
            raise RuntimeError(_service_error) from exc

    return _service


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class TicketRequest(BaseModel):
    ticket: str = Field(
        ...,
        min_length=1,
        description="Free-text SAP support ticket description.",
        json_schema_extra={
            "example": "Vendor replication to ECC failed with an RFC timeout."
        },
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def home():
    """Health probe used by the dashboard's sidebar status panel."""
    return {
        "status": "Running",
        "application": "SAP MDG Intelligent Support Assistant",
        "version": app.version,
        "model_loaded": _service is not None,
    }


@app.get("/health")
def health():
    """Detailed readiness information."""
    try:
        service = get_service()
    except RuntimeError as exc:
        return {
            "status": "degraded",
            "detail": str(exc),
            "hint": "Run 'python main.py' to build the embeddings and FAISS index.",
        }

    return {
        "status": "ready",
        "knowledge_records": len(service.retriever.records),
        "faiss_vectors": service.retriever.faiss.index.ntotal,
        "llm_model": service.llm.model,
        "llm_available": service.llm.is_available(),
    }


@app.post("/analyze-ticket")
def analyze_ticket(request: TicketRequest):
    """Analyse a support ticket and return a grounded recommendation."""
    start = time.time()

    ticket = request.ticket.strip()

    if not ticket:
        return {
            "status": "error",
            "message": "The ticket description is empty.",
            "response_time": 0.0,
            "retrieved_records": 0,
            "recommendation": {},
            "similar_incidents": [],
        }

    try:
        return get_service().analyze_ticket(ticket)

    except Exception as exc:  # noqa: BLE001 - never leak a bare traceback
        traceback.print_exc()
        return {
            "status": "error",
            "message": f"{type(exc).__name__}: {exc}",
            "ticket": ticket,
            "response_time": round(time.time() - start, 3),
            "retrieved_records": 0,
            "recommendation": {},
            "similar_incidents": [],
        }

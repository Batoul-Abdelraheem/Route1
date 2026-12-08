"""FastAPI REST API exposing the SVU & SVNU Bilingual RAG System."""

from __future__ import annotations

import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag.config import BASE_DIR, get_settings
from rag.pipeline import SVURagPipeline
from rag.query_rewriter import rewrite_question
from rag.stage6_generator import detect_language, not_found_message
from rag.streaming import stream_answer

logger = logging.getLogger("svu_rag.api")

_pipeline: SVURagPipeline | None = None
_hits: dict[str, deque] = defaultdict(deque)
UNANSWERED_LOG = BASE_DIR / "logs" / "unanswered.jsonl"
_TRUE = {"1", "true", "yes", "on"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline
    _pipeline = SVURagPipeline(settings=get_settings())
    if _pipeline.indexer.get_stats()["total_chunks"] == 0:
        if os.getenv("AUTO_BUILD_INDEX", "false").strip().lower() in _TRUE:
            _pipeline.build_index(reset=False)
        else:
            logger.warning(
                "ChromaDB index is empty. Run `python -m scripts.build_index` or set AUTO_BUILD_INDEX=true."
            )
    yield


app = FastAPI(
    title="SVU & SVNU Admissions RAG API",
    description=(
        "Bilingual (Arabic/English) Retrieval-Augmented Generation API for South Valley University "
        "(Public - SVU) & South Valley National University (National - SVNU) admissions."
    ),
    version="1.1.0",
    lifespan=lifespan,
)

_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,  # "*" + credentials is rejected by browsers
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----------------------------- security -----------------------------

def _auth(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    """If API_KEY is set in the environment, every guarded endpoint requires X-API-Key."""
    expected = os.getenv("API_KEY", "").strip()
    if expected and not secrets.compare_digest((x_api_key or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


def _rate_limit(request: Request) -> None:
    """Simple in-memory sliding window per client IP. RATE_LIMIT_PER_MIN=0 disables it."""
    limit = int(os.getenv("RATE_LIMIT_PER_MIN", "30"))
    if limit <= 0:
        return
    key = request.client.host if request.client else "unknown"
    now = time.time()
    window = _hits[key]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests. Try again in a minute.")
    window.append(now)


GUARDS = [Depends(_auth), Depends(_rate_limit)]


# ----------------------------- models -----------------------------

class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=2000)


class RetrieveRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="User query in Arabic or English")
    top_k: int | None = Field(default=None, ge=1, le=20)
    min_similarity: float | None = Field(default=None, ge=0.0, le=1.0)
    university_type: str | None = Field(
        default=None, description="Optional filter: 'National', 'Public', or 'Public / National'"
    )
    student_type: str | None = Field(default=None, description="Optional filter: 'Regular' or 'International'")


class AskRequest(RetrieveRequest):
    history: list[HistoryTurn] = Field(
        default_factory=list,
        max_length=10,
        description="Optional previous turns; used to turn follow-up questions into standalone ones.",
    )


# ----------------------------- helpers -----------------------------

def _get_pipeline() -> SVURagPipeline:
    if _pipeline is None:
        raise HTTPException(status_code=503, detail="RAG pipeline is not initialized yet.")
    return _pipeline


def _log_unanswered(question: str, reason: str) -> None:
    try:
        UNANSWERED_LOG.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": datetime.now(timezone.utc).isoformat(), "question": question, "reason": reason}
        with UNANSWERED_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        logger.exception("Could not write unanswered log")


def _map_gemini_error(exc: Exception) -> HTTPException:
    msg = str(exc)
    low = msg.lower()
    if "429" in msg or "resource_exhausted" in low or "quota" in low:
        return HTTPException(status_code=503, detail="Gemini quota exceeded. Try again later.")
    if "timed out" in low or "timeout" in low or "deadline" in low:
        return HTTPException(status_code=504, detail="Gemini request timed out.")
    if "api key" in low or "api_key" in low or "permission" in low or "401" in msg or "403" in msg:
        return HTTPException(status_code=400, detail="Gemini rejected the API key.")
    logger.exception("Generation failed")
    return HTTPException(status_code=502, detail="Generation failed upstream.")


def _resolve_question(req: AskRequest, pipeline: SVURagPipeline, api_key: str | None) -> str:
    if not req.history:
        return req.question
    key = api_key or pipeline.settings.gemini_api_key
    return rewrite_question(
        req.question,
        [t.model_dump() for t in req.history],
        api_key=key,
        model=pipeline.settings.gemini_model,
    )


# ----------------------------- endpoints -----------------------------

@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "SVU & SVNU Admissions RAG API",
        "docs": "/docs",
        "endpoints": {
            "health": "GET /health",
            "stats": "GET /stats",
            "retrieve": "POST /retrieve",
            "retrieve_public": "POST /retrieve/public",
            "retrieve_national": "POST /retrieve/national",
            "ask": "POST /ask",
            "ask_public": "POST /ask/public",
            "ask_national": "POST /ask/national",
            "ask_stream": "POST /ask/stream (plain-text streaming)",
        },
        "auth": "send X-API-Key if the server has API_KEY configured",
    }


@app.get("/health")
def health() -> dict[str, Any]:
    pipeline = _get_pipeline()
    stats = pipeline.indexer.get_stats()
    return {
        "status": "ok",
        "indexed_chunks": stats["total_chunks"],
        "embedding_model": pipeline.embedder.loaded_from,
        "retrieval_mode": "vector" if pipeline.embedder.available else "bm25",
        "hybrid": getattr(pipeline.retriever, "hybrid", False),
        "gemini_model": pipeline.settings.gemini_model,
        "gemini_api_key_configured": pipeline.generator.is_api_key_configured(),
    }


@app.get("/stats", dependencies=GUARDS)
def stats() -> dict[str, Any]:
    return _get_pipeline().indexer.get_stats()


@app.post("/retrieve", dependencies=GUARDS)
def retrieve(req: RetrieveRequest) -> dict[str, Any]:
    return _retrieve(req)


def _retrieve(req: RetrieveRequest, university_type: str | None = None) -> dict[str, Any]:
    pipeline = _get_pipeline()
    chunks = pipeline.retrieve(
        query=req.question,
        top_k=req.top_k,
        min_similarity=req.min_similarity,
        university_type=university_type or req.university_type,
        student_type=req.student_type,
    )
    return {
        "question": req.question,
        "count": len(chunks),
        "out_of_scope": not bool(chunks),
        "chunks": [
            {"chunk_id": c.chunk_id, "similarity": c.similarity, "metadata": c.metadata, "text": c.text}
            for c in chunks
        ],
    }


@app.post("/retrieve/public", dependencies=GUARDS)
def retrieve_public(req: RetrieveRequest) -> dict[str, Any]:
    """Retrieve only records for South Valley University's public university."""
    return _retrieve(req, university_type="Public")


@app.post("/retrieve/national", dependencies=GUARDS)
def retrieve_national(req: RetrieveRequest) -> dict[str, Any]:
    """Retrieve only records for South Valley National University."""
    return _retrieve(req, university_type="National")


def _ask(
    req: AskRequest,
    x_gemini_api_key: str | None,
    university_type: str | None = None,
) -> dict[str, Any]:
    pipeline = _get_pipeline()
    question = _resolve_question(req, pipeline, x_gemini_api_key)
    try:
        result = pipeline.ask(
            query=question,
            top_k=req.top_k,
            min_similarity=req.min_similarity,
            university_type=university_type or req.university_type,
            student_type=req.student_type,
            api_key_override=x_gemini_api_key,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise _map_gemini_error(exc) from exc

    if question != req.question:
        result["original_question"] = req.question
    result["out_of_scope"] = not bool(result.get("grounded"))
    if not result.get("grounded"):
        _log_unanswered(req.question, str(result.get("reason", "")))
    return result


@app.post("/ask", dependencies=GUARDS)
def ask(
    req: AskRequest,
    x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-API-Key"),
) -> dict[str, Any]:
    return _ask(req, x_gemini_api_key)


@app.post("/ask/public", dependencies=GUARDS)
def ask_public(
    req: AskRequest,
    x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-API-Key"),
) -> dict[str, Any]:
    """Answer using only South Valley University's public university records."""
    return _ask(req, x_gemini_api_key, university_type="Public")


@app.post("/ask/national", dependencies=GUARDS)
def ask_national(
    req: AskRequest,
    x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-API-Key"),
) -> dict[str, Any]:
    """Answer using only South Valley National University records."""
    return _ask(req, x_gemini_api_key, university_type="National")


@app.post("/ask/stream", dependencies=GUARDS)
def ask_stream(
    req: AskRequest,
    x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-API-Key"),
) -> StreamingResponse:
    pipeline = _get_pipeline()
    if not pipeline.generator.is_api_key_configured(x_gemini_api_key):
        raise HTTPException(status_code=400, detail="GEMINI_API_KEY is not configured.")

    question = _resolve_question(req, pipeline, x_gemini_api_key)
    chunks = pipeline.retrieve(
        query=question,
        top_k=req.top_k,
        min_similarity=req.min_similarity,
        university_type=req.university_type,
        student_type=req.student_type,
    )
    if not chunks:
        _log_unanswered(req.question, "no_relevant_chunks")
        text = not_found_message(detect_language(question))
        return StreamingResponse(
            iter([text]),
            media_type="text/plain; charset=utf-8",
            headers={"X-RAG-Out-Of-Scope": "true"},
        )

    return StreamingResponse(
        stream_answer(pipeline.generator, question, chunks, x_gemini_api_key),
        media_type="text/plain; charset=utf-8",
    )


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run("app.api:app", host=settings.host, port=settings.port, reload=False)

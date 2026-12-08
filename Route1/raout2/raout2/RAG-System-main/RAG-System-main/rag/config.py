"""Centralized configuration loaded from .env and environment variables."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


def _resolve_path(raw_path: str) -> Path:
    path = Path(raw_path)
    return path if path.is_absolute() else (BASE_DIR / path).resolve()


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    base_dir: Path
    data_dir: Path
    chroma_db_dir: Path
    chroma_collection_name: str
    embedding_model_name: str
    embedding_model_dir: Path
    allow_model_download: bool
    chunk_size: int
    chunk_overlap: int
    top_k: int
    min_similarity_score: float
    gemini_api_key: str
    gemini_model: str
    host: str
    port: int


def get_settings() -> Settings:
    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or ""
    ).strip()

    chunk_size = int(os.getenv("CHUNK_SIZE", "1100"))
    chunk_overlap = int(os.getenv("CHUNK_OVERLAP", "180"))
    top_k = int(os.getenv("TOP_K", "6"))
    min_similarity_score = float(os.getenv("MIN_SIMILARITY_SCORE", "0.69"))
    port = int(os.getenv("PORT", "8001"))

    if chunk_size < 1:
        raise ValueError("CHUNK_SIZE must be a positive integer.")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("CHUNK_OVERLAP must be non-negative and smaller than CHUNK_SIZE.")
    if top_k < 1:
        raise ValueError("TOP_K must be a positive integer.")
    if not math.isfinite(min_similarity_score) or not 0.0 <= min_similarity_score <= 1.0:
        raise ValueError("MIN_SIMILARITY_SCORE must be a number between 0 and 1.")
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535.")

    return Settings(
        base_dir=BASE_DIR,
        data_dir=_resolve_path(os.getenv("DATA_DIR", "./data")),
        chroma_db_dir=_resolve_path(os.getenv("CHROMA_DB_DIR", "./chroma_db")),
        chroma_collection_name=os.getenv("CHROMA_COLLECTION_NAME", "svu_admissions"),
        embedding_model_name=os.getenv("EMBEDDING_MODEL_NAME", "intfloat/multilingual-e5-base"),
        embedding_model_dir=_resolve_path(os.getenv("EMBEDDING_MODEL_DIR", "./models/multilingual-e5-base")),
        allow_model_download=_parse_bool(os.getenv("ALLOW_MODEL_DOWNLOAD"), default=False),
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        top_k=top_k,
        min_similarity_score=min_similarity_score,
        gemini_api_key=api_key,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        host=os.getenv("HOST", "0.0.0.0"),
        port=port,
    )

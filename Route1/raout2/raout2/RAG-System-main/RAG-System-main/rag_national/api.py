"""National-university API using only this package's dataset and ChromaDB index."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import uvicorn

PACKAGE_DIR = Path(__file__).resolve().parent
os.environ["DATA_DIR"] = str(PACKAGE_DIR / "data")
os.environ["CHROMA_DB_DIR"] = str(PACKAGE_DIR / "chroma_db")
os.environ["CHROMA_COLLECTION_NAME"] = "svnu_national_admissions"
os.environ.setdefault("PORT", "8002")

from app import api as shared_api  # noqa: E402

app = shared_api.app
app.title = "South Valley National University Admissions RAG API"
app.description = "Bilingual API for South Valley National University admissions, using only rag_national/data."

# This deployment exposes only the national dataset through its own /ask and /retrieve paths.
keep_paths = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc", "/health", "/stats"}
app.router.routes = [route for route in app.router.routes if getattr(route, "path", None) in keep_paths]
app.openapi_schema = None


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": app.title,
        "docs": "/docs",
        "dataset": "national",
        "endpoints": {"health": "GET /health", "retrieve": "POST /retrieve", "ask": "POST /ask"},
    }


app.add_api_route("/", root, methods=["GET"])
app.add_api_route("/retrieve", shared_api.retrieve_national, methods=["POST"], dependencies=shared_api.GUARDS)
app.add_api_route("/ask", shared_api.ask_national, methods=["POST"], dependencies=shared_api.GUARDS)


if __name__ == "__main__":
    settings = shared_api.get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port, reload=False)

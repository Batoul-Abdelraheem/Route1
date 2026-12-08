"""app.py - FastAPI service.

Run (from this folder):
    uvicorn app:app --host 0.0.0.0 --port 8001

POST /ask   {"question": "...", "faculty": "..."(optional)}
        ->  {"status": "...", "answer": "...", "sources": [{"url": "...", "retrieved_at": "YYYY-MM-DD"}]}
GET  /health
"""
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict

from function import gov_admin_structure
from search import get_searcher


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_searcher()          # build the indexes once at start-up, not on the first request
    yield


app = FastAPI(title="Qena University - Administrative Structure API", lifespan=lifespan)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")      # extra fields (e.g. "domain") are accepted and ignored
    question: str
    faculty: Optional[str] = None


class Source(BaseModel):
    url: str
    retrieved_at: str


class AskResponse(BaseModel):
    status: str            # answered | needs_clarification | not_published | not_found
    answer: str
    sources: List[Source]


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> dict:
    if not req.question.strip():
        return {"status": "needs_clarification", "answer": "ما السؤال الذي تريد طرحه؟", "sources": []}
    return gov_admin_structure(req.question, req.faculty)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "search_backend": get_searcher().backend}

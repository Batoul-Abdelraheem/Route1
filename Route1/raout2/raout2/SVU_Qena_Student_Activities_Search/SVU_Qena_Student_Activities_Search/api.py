from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from search_function import svu_activities_search


app = FastAPI(
    title="SVU Qena Student Activities Search API",
    description="Keyword and semantic search over SVU Qena student activities.",
    version="1.0.0",
)


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The user's search question")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of results per search method")


@app.get("/")
def home():
    return {
        "message": "SVU Qena Student Activities Search API is running",
        "docs": "/docs",
        "search_endpoint": "POST /search",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/search")
def search_activities(request: SearchRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="question must not be empty")

    try:
        return svu_activities_search(question, top_k=request.top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(exc)}")

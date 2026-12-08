from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from search_function import svu_activities_search

app = FastAPI(
    title="SVU Qena Student Activities Search API",
    description="Search South Valley University student activities using keyword and semantic search.",
    version="1.0.0",
)


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1, description="The question or search query")
    top_k: int = Field(default=5, ge=1, le=20, description="Maximum results per search method")


def make_json_safe(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Convert NumPy/Pandas scalar values to normal Python values for JSON serialization.
    safe_results = []
    for result in results:
        safe_results.append({
            key: value.item() if hasattr(value, "item") else value
            for key, value in result.items()
        })
    return safe_results


@app.get("/")
def home():
    return {"message": "SVU Activities Search API is running", "search_endpoint": "POST /search", "docs": "/docs"}


@app.post("/search")
def search_activities(request: SearchRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question must not be empty")

    try:
        results = svu_activities_search(question, top_k=request.top_k)
        return {
            "question": results["query"],
            "keyword_results": make_json_safe(results["keyword"]),
            "vector_results": make_json_safe(results["vector"]),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(exc)}") from exc

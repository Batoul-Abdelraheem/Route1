from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from search_function import svnu_activities_search

app = FastAPI(
    title="SVNU Student Activities Search API",
    description="Search for South Valley National University student activities",
    version="1.0.0"
)


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1)
    top_k: int = Field(default=3, ge=1, le=20)


@app.get("/")
def home():
    return {
        "message": "SVNU Student Activities Search API is running",
        "project": "Student Activities Search"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/search")
def search(request: SearchRequest):
    try:
        return svnu_activities_search(
            request.question.strip(),
            top_k=request.top_k
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

import requests

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


app = FastAPI(
    title="SVNU Complete University Assistant",
    description="Main Gateway connecting Route 1 and Route 2",
    version="1.0.0"
)

ROUTE2_URL = "http://127.0.0.1:9005"


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)


@app.get("/")
def home():
    return {
        "message": "SVNU Complete University Assistant is running",
        "gateway": "online",
        "route2_url": ROUTE2_URL
    }


@app.get("/health")
def health():
    try:
        response = requests.get(
            f"{ROUTE2_URL}/health",
            timeout=10
        )
        response.raise_for_status()

        return {
            "gateway": "online",
            "route2": "online",
            "services": response.json()
        }

    except requests.RequestException as e:
        raise HTTPException(
            status_code=503,
            detail=f"Route 2 is unavailable: {str(e)}"
        )


@app.post("/ask")
def ask(request: AskRequest):
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty"
        )

    try:
        response = requests.post(
            f"{ROUTE2_URL}/ask",
            json={"question": question},
            timeout=180
        )

        response.raise_for_status()

        return {
            "question": question,
            "status": "success",
            "result": response.json()
        }

    except requests.Timeout:
        raise HTTPException(
            status_code=504,
            detail="The request timed out"
        )

    except requests.RequestException as e:
        raise HTTPException(
            status_code=502,
            detail=f"Error connecting to Route 2: {str(e)}"
        )

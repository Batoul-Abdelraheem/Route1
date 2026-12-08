from fastapi import FastAPI
import requests

app = FastAPI(
    title="SVNU Unified RAG API",
    description="API that routes questions to the appropriate university knowledge system",
    version="1.0.0"
)
@app.get("/health")
def health():
    return {
        "status": "ok",
        "message": "Unified RAG API is running"
    }
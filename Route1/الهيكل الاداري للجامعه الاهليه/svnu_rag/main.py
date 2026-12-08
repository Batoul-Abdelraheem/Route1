from fastapi import FastAPI
from pydantic import BaseModel, Field
from phase4_answering import grounded_answer

app = FastAPI(title="SVNU Search API")

class AskRequest(BaseModel):
    question: str
    k: int = Field(5, ge=1, le=10)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ask")
def ask(req: AskRequest):
    result = grounded_answer(req.question, k=req.k)
    return {"answer": result["answer"]}
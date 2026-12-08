
import requests

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator


class AskRequest(BaseModel):
    question: str

    @field_validator("question")
    @classmethod
    def validate_question(cls, value):
        if not value.strip():
            raise ValueError("Question cannot be empty")
        return value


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


@app.get("/services-health")
def services_health():
    services = {
        "admission": "http://127.0.0.1:9000/health",
        "news": "http://127.0.0.1:9001/health",
        "svnu_admin": "http://127.0.0.1:9002/health",
        "government": "http://127.0.0.1:9004/health"
    }

    results = {}

    for name, url in services.items():
        try:
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            results[name] = "online"

        except requests.RequestException:
            results[name] = "offline"

    return results


def classify_question(question: str):
    question = question.strip().lower()

    # News questions
    news_keywords = [
        "خبر", "أخبار", "مبادرة", "فعالية",
        "حدث", "إعلان", "مسابقة", "نشاط"
    ]

    # Government university questions
    gov_keywords = [
        "الجامعة الحكومية",
        "جامعة جنوب الوادي الحكومية",
        "جامعة قنا الحكومية"
    ]

    # Administrative structure questions
    admin_keywords = [
        "رئيس الجامعة", "رئيس جامعة",
        "نائب رئيس", "مدير",
        "مدير البرنامج", "الهيكل الإداري",
        "شؤون الطلاب", "إدارة الكلية"
    ]

    # Admission and study questions
    admission_keywords = [
        "قبول", "تقديم", "تنسيق", "مصروفات",
        "شروط التقديم", "شروط القبول",
        "الطلاب الوافدين", "طالب وافد",
        "أوراق التقديم", "التحاق",
        "كلية", "برنامج دراسي"
    ]

    if any(word in question for word in news_keywords):
        return "news"

    elif any(word in question for word in gov_keywords):
        return "government"

    elif any(word in question for word in admin_keywords):
        return "svnu_admin"

    elif any(word in question for word in admission_keywords):
        return "admission"

    return "unknown"


@app.get("/classify")
def test_classification(question: str):
    project = classify_question(question)

    return {
        "question": question,
        "selected_project": project
    }


@app.post("/ask")
def ask(req: AskRequest):
    question = req.question
    project = classify_question(question)

    if project == "admission":
        url = "http://127.0.0.1:9000/ask"
        data = {"question": question}

    elif project == "news":
        url = "http://127.0.0.1:9001/ask"
        data = {"question": question}

    elif project == "svnu_admin":
        url = "http://127.0.0.1:9002/ask"
        data = {"question": question, "k": 5}

    elif project == "government":
        url = "http://127.0.0.1:9004/ask"
        data = {"question": question, "faculty": None}

    else:
        raise HTTPException(
            status_code=400,
            detail="Could not classify the question"
        )

    try:
        response = requests.post(url, json=data, timeout=120)
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        raise HTTPException(
            status_code=502,
            detail=f"Error connecting to {project} service: {str(e)}"
        )

from fastapi import FastAPI
from pydantic import BaseModel, Field
import requests
from concurrent.futures import ThreadPoolExecutor

app = FastAPI(
    title="SVNU Unified Student Assistant",
    description="Unified API integrating five South Valley University systems",
    version="3.0.0"
)


class QuestionRequest(BaseModel):
    question: str = Field(..., min_length=1)


SERVICES = {
    "courses": "http://127.0.0.1:8001",
    "rag": "http://127.0.0.1:8002",
    "student_activities": "http://127.0.0.1:8003",
    "svu_activities": "http://127.0.0.1:8004",
    "unistaff": "http://127.0.0.1:8005",
    "route1": "http://127.0.0.1:9003",  # NEW (1): Route 1 Unified API
}


def call_service(url, endpoint, payload):
    try:
        response = requests.post(
            f"{url}{endpoint}",
            json=payload,
            timeout=120  # كانت 60، زوّدتها لأن Route 1 ممكن يبطّأ
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": str(e)}


def route_question(question):
    q = question.strip().lower()

    # NEW (2): Route 1 keywords (News + Government + SVNU Admin)
    route1_keywords = [
        # News
        "خبر", "أخبار", "مبادرة", "إعلان",
        # Government
        "الجامعة الحكومية",
        "جامعة جنوب الوادي الحكومية",
        "جامعة قنا الحكومية",
        # SVNU Admin
        "رئيس الجامعة", "رئيس جامعة",
        "نائب رئيس", "مدير",
        "الهيكل الإداري", "شؤون الطلاب", "إدارة الكلية",
    ]

    # University admissions and college information
    rag_keywords = [
        "كلية", "كليات", "الكليات",
        "جامعة أهلية", "الجامعة الأهلية",
        "جامعة جنوب الوادي الأهلية",
        "التقديم", "القبول", "التنسيق",
        "شروط القبول", "المصروفات",
        "الطلاب الوافدين", "طالب وافد",
        "الثانوية العامة", "الثانوية الأزهرية",
        "صيدلة", "طب", "تمريض", "ألسن",
        "admission", "admissions", "college",
        "colleges", "national university",
        "eligibility", "tuition", "application"
    ]

    staff_keywords = [
        "دكتور", "دكتورة", "عضو هيئة التدريس",
        "أعضاء هيئة التدريس", "مدرس", "أستاذ",
        "أستاذ مساعد", "معيد", "بريد إلكتروني",
        "ايميل", "إيميل", "تخصص", "كلية",
        "قسم", "أقسام", "عدد الكليات",
        "عدد الأقسام", "faculty", "department",
        "professor", "staff", "email"
    ]

    activity_keywords = [
        "نشاط", "أنشطة", "الأنشطة",
        "فعاليات", "فعالية", "مسابقة",
        "مسابقات", "حدث", "أحداث",
        "مجتمع", "ندوة", "ندوات",
        "ورشة", "ورش", "احتفالية",
        "رحلة", "تدريب", "activities",
        "events", "workshop"
    ]

    course_keywords = [
        "مادة", "مواد", "مقرر", "مقررات",
        "منهج", "مناهج", "محاضرة",
        "محاضرات", "سنة أولى", "سنة ثانية",
        "سنة ثالثة", "سنة رابعة",
        "الفرقة الأولى", "الفرقة الثانية",
        "الفرقة الثالثة", "الفرقة الرابعة",
        "ترم", "ترم أول", "ترم ثاني",
        "credit", "course", "courses",
        "subject", "subjects", "curriculum"
    ]

    # NEW (2): Route 1 يتفحص الأول، قبل rag
    if any(word in q for word in route1_keywords):
        return "route1"

    # Give admissions questions priority over generic college keywords.
    if any(word in q for word in rag_keywords):
        return "rag"

    if any(word in q for word in staff_keywords):
        return "unistaff"

    if any(word in q for word in activity_keywords):
        return "activities"

    if any(word in q for word in course_keywords):
        return "courses"

    return "courses"


@app.get("/")
def home():
    return {
        "message": "SVNU Unified Assistant is running",
        "version": "3.0.0",
        "services": list(SERVICES.keys())
    }


@app.get("/health")
def health():
    results = {}

    for name, url in SERVICES.items():
        try:
            response = requests.get(
                f"{url}/openapi.json",
                timeout=5
            )

            results[name] = (
                "online" if response.status_code == 200 else "error"
            )

        except requests.RequestException:
            results[name] = "offline"

    return {
        "status": "ok",
        "services": results
    }


@app.post("/ask")
def ask(request: QuestionRequest):
    question = request.question.strip()
    project = route_question(question)

    # NEW (3): Route 1 Unified API (News + Government + SVNU Admin)
    if project == "route1":
        result = call_service(
            SERVICES["route1"],
            "/ask",
            {"question": question}
        )

        return {
            "question": question,
            "project": "Route 1 Unified API",
            "result": result
        }

    # RAG Admissions System
    if project == "rag":
        result = call_service(
            SERVICES["rag"],
            "/ask",
            {
                "question": question,
                "top_k": 5,
                "min_similarity": 0.0
            }
        )

        return {
            "question": question,
            "project": "SVU RAG Admissions",
            "result": result
        }

    # Courses
    if project == "courses":
        result = call_service(
            SERVICES["courses"],
            "/ask",
            {
                "question": question,
                "history": [],
                "university": "ahli"
            }
        )

        return {
            "question": question,
            "project": "Courses",
            "result": result
        }

    # UniStaff
    if project == "unistaff":
        result = call_service(
            SERVICES["unistaff"],
            "/ask",
            {"question": question}
        )

        return {
            "question": question,
            "project": "SVU UniStaff",
            "result": result
        }

    # Student Activities + SVU Qena Activities
    if project == "activities":

        requests_data = [
            (
                SERVICES["student_activities"],
                "/search",
                {
                    "question": question,
                    "top_k": 3
                }
            ),
            (
                SERVICES["svu_activities"],
                "/search",
                {
                    "question": question,
                    "top_k": 5
                }
            )
        ]

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(
                    call_service,
                    url,
                    endpoint,
                    payload
                )
                for url, endpoint, payload in requests_data
            ]

            results = [
                future.result()
                for future in futures
            ]

        return {
            "question": question,
            "project": "Student Activities Search",
            "results": {
                "student_activities": results[0],
                "svu_qena_activities": results[1]
            }
        }
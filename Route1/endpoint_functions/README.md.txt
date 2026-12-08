
# SVNU Unified RAG API

## 1. Project Overview

SVNU Unified RAG API is an integrated system that connects four independent university knowledge systems through a single API.

The system receives a user's question, classifies it based on keywords, and automatically routes it to the appropriate RAG service.

The goal is to provide one unified interface for accessing different types of university information.

## 2. System Architecture

The system consists of four independent RAG services and one Unified API.

| Service | Port | Description |
|---|---|---|
| Admission | 8000 | University admission and application information |
| News | 8001 | University news, events, and activities |
| SVNU Admin | 8002 | Administrative structure of the national university |
| Unified API | 8003 | Classifies questions and routes them to the correct service |
| Government | 8004 | Government university information |

## 3. Technologies Used

- Python
- FastAPI
- Uvicorn
- Requests
- Pydantic
- Retrieval-Augmented Generation (RAG)
- REST APIs

## 4. How the System Works

1. The user sends a question to the Unified API.
2. The API validates the question.
3. The classification function analyzes the question using predefined keywords.
4. The system selects the appropriate RAG service.
5. The Unified API sends the question to that service.
6. The selected service processes the question and returns its response.
7. The Unified API returns the response to the user.

## 5. Main Endpoints

### GET /health

Checks whether the Unified API is running.

### GET /services-health

Checks the availability of all four connected services.

### GET /classify

Tests the question classification process.

Example:

`GET /classify?question=من هو مدير برنامج الذكاء الاصطناعي؟`

### POST /ask

Receives a question and routes it to the appropriate service.

Example request:

```json
{
  "question": "من هو رئيس جامعة جنوب الوادي الأهلية؟"
}
```

## 6. Installation

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows activation:

```bash
.venv\Scripts\activate
```

Install the required libraries:

```bash
pip install fastapi uvicorn requests
```

## 7. Running the Unified API

Run the following command from the `endpoint_functions` directory:

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8003
```

Make sure all four connected services are running on their assigned ports.

## 8. API Documentation

After starting the Unified API, open:

`http://127.0.0.1:8003/docs`

This page provides interactive API documentation using Swagger UI.

## 9. Error Handling

The system handles several error cases:

- Empty questions are rejected through input validation.
- Unclassified questions return HTTP 400.
- Connection failures to downstream services return HTTP 502.
- Service availability can be checked using `/services-health`.

## 10. Project Structure

```text
Route1/
│
├── Project_Gov/
├── svu_rag/
├── News_Team/
├── الهيكل الاداري للجامعه الاهليه/
│
└── endpoint_functions/
    ├── .venv/
    ├── main.py
    ├── main_old.py
    └── README.md
```

## 11. Important Notes

- Each service must be started in its own terminal.
- The Unified API must run on port 8003.
- All connected services must remain available while using the integrated system.
- Each individual project has its own dependencies and configuration.
- API credentials should be kept private and should not be uploaded to public repositories.

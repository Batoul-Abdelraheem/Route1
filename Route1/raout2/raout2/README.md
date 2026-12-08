# SVNU Unified System

## 1. Project Overview
This project integrates five independent university-related systems into one unified system using a central Aggregation API.

The Aggregation API receives user questions, identifies the appropriate service, forwards the question to it, and returns the result.

## 2. System Architecture

The system consists of five services and one central API:

| Service | Port | Description |
|---|---:|---|
| Courses | 8001 | Course-related queries |
| RAG Admissions | 8002 | University admission information |
| Student Activities | 8003 | Student activities search |
| SVU Activities | 8004 | University activities and events |
| UniStaff | 8005 | Academic staff information |
| Aggregation API | 8000 | Central routing and integration |

## 3. Project Structure

The main project directory contains:

- `aggregation2_api.py`: Central API responsible for routing requests.
- `courses_Youssef_Mahmoud`: Courses service.
- `RAG-System-main`: Admissions RAG service.
- `student_activities_search`: Student activities service.
- `SVU_Qena_Student_Activities_Search`: University activities service.
- `svu_unistaff`: Academic staff knowledge graph service.

## 4. Running the System

Each service must be started in a separate terminal window.

Start the services using their respective project instructions.

Start the Aggregation API from the main directory:

```bash
cd /d D:\raout2
python -m uvicorn aggregation2_api:app --host 127.0.0.1 --port 8000 --reload
```

## 5. API Documentation

After starting the Aggregation API, open:

http://127.0.0.1:8000/docs

To check service availability:

http://127.0.0.1:8000/health

## 6. Testing

The system has been tested for service connectivity and selected queries.

Examples:
- Course-related questions.
- University admission questions.
- Student activities questions.
- University events questions.
- Academic staff count queries.

The UniStaff service successfully returned an academic staff count of 2100.

## 7. Current Status

Completed:
- Integration of five independent services.
- Central Aggregation API setup.
- Question routing implementation.
- Initial connectivity and query testing.

Remaining:
- Improve general academic staff queries and staff listing in UniStaff.
- Complete testing of all routes.
- Verify answer accuracy across all services.
- Complete the integration between Route 1 and Route 2 according to the team's design.

## 8. Notes

- All services must be running for the complete system to work.
- The ports listed above must remain available.
- The current setup uses localhost and is intended for local testing.
- Check each service's dependencies before running it.
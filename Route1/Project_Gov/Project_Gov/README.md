# Qena Public University — Administrative Structure API & Dataset

Answers questions about the administrative structure of Qena Public University (University President, Vice Presidents, Secretary General, and the Deans, Vice Deans, Secretaries, Department Chairs, and Supervisors across all 18 faculties) based on `gov_data.csv` (231 curated records).

## Folder Contents

| File / Folder | Purpose |
|---|---|
| `app.py` | FastAPI service exposing `POST /ask` and `GET /health`. |
| `function.py` | `gov_admin_structure(question, faculty=None)` returning `status`, `answer`, and `sources`. |
| `search.py` | Row-to-sentence chunking, Arabic normalization, BM25, vector search, and Reciprocal Rank Fusion (RRF). |
| `gov_data.csv` | Curated, search-ready dataset (231 records). |
| `gov_sample_10.csv` | 10-row sample for the Faculty of Science. |
| `coverage.csv` | Coverage per faculty: named roles, unpublished roles, and departments. |
| `test_questions.json` + `run_tests.py` | 30 evaluation questions and test runner: `python run_tests.py`. |
| `inputs/` | Manual inputs: `review.csv`, `sources.csv`, `faculties.csv`, and `labels.json`. |
| `build.py` | Rebuilds `gov_data.csv`, `gov_sample_10.csv`, and `coverage.csv` from `inputs/`. |
| `scrape.py` | Fetches approved source pages/PDFs from the university website for review. |
| `raw_data.csv` & `scrape_issues.csv` | Output of `scrape.py`: extracted raw lines and failed/empty sources log. |

## Setup & Running the API

```sh
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8001
```

No API keys or `.env` file are required.

- **Embeddings backend:** When `sentence-transformers` is installed and internet is available on first run, `search.py` uses `intfloat/multilingual-e5-small` (cached under `.cache/`). Otherwise, it automatically falls back to character n-gram TF-IDF (`scikit-learn`) with no errors. Override with `EMBED_BACKEND=e5` or `EMBED_BACKEND=tfidf`. `GET /health` reports the active backend.
- **Run evaluation tests:** `python run_tests.py` (add `-v` for verbose output).

## Request & Response (`POST /ask`)

`POST /ask` accepts JSON with required `question` and optional `faculty` (when known from an earlier turn). Extra fields such as `domain` are accepted and ignored. All responses return HTTP 200 with the outcome in `status`.

```sh
curl -X POST http://localhost:8001/ask -H "Content-Type: application/json" \
  -d '{"question": "من هو وكيل الكلية لشؤون التعليم والطلاب؟", "faculty": "كلية التربية النوعية"}'
```

```json
{
  "status": "answered",
  "answer": "وكيل كلية التربية النوعية لشئون التعليم والطلاب — أحمد حلمي.",
  "sources": [
    {
      "url": "https://www.svu.edu.eg/ar/رئيس-جامعة-قنا-يشهد-إبداعات-طلاب-الترب/",
      "retrieved_at": "2026-12-04"
    }
  ]
}
```

| `status` | Meaning | `sources` |
|---|---|---|
| `answered` | Documented answer found | Official page URL(s) and `retrieved_at` |
| `needs_clarification` | Faculty is missing or unrecognized | `[]` |
| `not_published` | Role exists, but holder name is not published in the official source | Reviewed official page URL and `retrieved_at` |
| `not_found` | No documented record found or question is out of scope | `[]` |

### API Behavior Notes

- If `question` explicitly names a faculty, it takes precedence over the `faculty` parameter.
- University-level queries (President, Vice Presidents, Secretary General) ignore `faculty`.
- Multi-holder roles (e.g., asking for Vice Presidents without specifying a sector) return all matching holders.
- Routing between the public and national universities is handled by the integration layer; this API covers Qena Public University only.

## Data Pipeline & Maintenance

### Rebuilding the dataset (`build.py`)

```sh
python build.py
```

Reads `inputs/` (no internet connection required, does not read `raw_data.csv`) and regenerates `gov_data.csv`, `gov_sample_10.csv`, and `coverage.csv`. Stops with a descriptive error if any input is inconsistent.

- **`inputs/review.csv`** (edited manually with UTF-8 encoding):
  - `excerpt` and `name_as_published`: published evidence text and exact name inside it (`build.py` enforces `name_as_published in excerpt` for `named` rows).
  - `approved_spelling`: normalized/unified Arabic spelling when needed.
  - `role` and `title`: role-type code (defined in `inputs/labels.json`) and full official Arabic title.
  - `decision`: `named`, `not_published`, `department_only`, or `hold`.
  - `note`: optional review note (reasons for any `hold` decisions).
- The source list (`inputs/sources.csv`) and initial review were prepared with AI assistance and verified against official university sources (as of 4 December 2026).

### Refreshing raw scrapes (`scrape.py`)

```sh
python scrape.py
```

Downloads each URL in `inputs/sources.csv` (HTML or PDF; `#page=N` reads only that page) and overwrites `raw_data.csv` and `scrape_issues.csv`. Any new source must be added to `inputs/sources.csv` before referencing it in `inputs/review.csv`.

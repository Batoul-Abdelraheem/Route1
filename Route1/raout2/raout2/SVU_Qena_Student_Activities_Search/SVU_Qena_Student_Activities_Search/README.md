# SVU Qena Student Activities Search API

FastAPI wrapper around the existing keyword and semantic search logic.

## Project structure

```text
SVU_Qena_Student_Activities_Search_API/
├── api.py
├── search_function.py
├── requirements.txt
└── data/
    └── SVU_Qena_Student_Activities_All_Years_Corrected.csv
```

## Install

```bash
pip install -r requirements.txt
```

The first run may download the Sentence Transformers model:
`paraphrase-multilingual-MiniLM-L12-v2`.

## Run

Run this command from the project folder:

```bash
uvicorn api:app --host 0.0.0.0 --port 8001 --reload
```

## Endpoint

- Method: `POST`
- Path: `/search`
- Local URL: `http://127.0.0.1:8001/search`
- Request content type: `application/json`

Example request:

```json
{
  "question": "ما هي الأنشطة الفنية؟",
  "top_k": 5
}
```

The response contains:
- `query`: the submitted question
- `keyword`: TF-IDF keyword-search results
- `vector`: Sentence Transformers semantic-search results

Each result includes the activity metadata, source URL, review flag, score, and matching text chunk.

## Swagger UI

After starting the server, open:

`http://127.0.0.1:8001/docs`

## Notes

- The CSV is expected in the `data` folder with the exact filename shown above.
- Academic-year values in `Date` are kept as text (for example, `2018/2019`).
- `Needs_Review` and `Label_Source` are returned as metadata; the API does not independently verify those labels.

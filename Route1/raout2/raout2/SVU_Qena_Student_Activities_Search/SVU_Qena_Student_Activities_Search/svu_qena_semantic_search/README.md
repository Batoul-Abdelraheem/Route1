# SVU Qena Student Activities Semantic Search

This project applies the same search workflow as the reference project to the supplied South Valley University student activities dataset.

## Project files
- `data/SVU_Qena_Student_Activities_All_Years_Corrected.csv`: original supplied dataset.
- `search_function.py`: cleaning, chunking, TF-IDF keyword search, multilingual vector search, and result display.
- `requirements.txt`: required Python packages.

## Setup
Open a terminal in this folder and run:

```bash
pip install -r requirements.txt
```

## Run
```bash
python search_function.py
```

The first run may download the multilingual Sentence Transformers model:
`paraphrase-multilingual-MiniLM-L12-v2`

## Use in another Python file
```python
from search_function import svu_activities_search

results = svu_activities_search("الملتقى الفني", top_k=5)
```

## Notes
- The `Date` column contains academic-year values such as `2018/2019`; it is kept as text and is not converted into a calendar date.
- The original columns are retained in the CSV.
- Search results keep the activity ID, source URL, label source, and review flag.
- The supplied dataset currently marks its records with `Needs_Review = True`. This flag is preserved and displayed; it is not treated as a confirmed/verified label.
- Keyword search uses TF-IDF. Vector search uses multilingual sentence embeddings. Both search methods operate over the same text chunks.


## Run as an API (FastAPI)
Install dependencies:

```bash
pip install -r requirements.txt
```

Start the API from this project folder:

```bash
uvicorn api:app --host 0.0.0.0 --port 8001 --reload
```

Send a POST request to `http://127.0.0.1:8001/search` with JSON body:

```json
{
  "question": "ما هي الأنشطة الفنية؟",
  "top_k": 5
}
```

The response contains `keyword_results` (TF-IDF) and `vector_results` (semantic search). Interactive API documentation is available at `http://127.0.0.1:8001/docs`.

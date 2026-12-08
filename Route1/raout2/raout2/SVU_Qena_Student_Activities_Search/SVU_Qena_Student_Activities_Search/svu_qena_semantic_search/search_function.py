from pathlib import Path
import re
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "SVU_Qena_Student_Activities_All_Years_Corrected.csv"


def clean_activity_text(text):
    if pd.isna(text):
        return ""
    text = str(text)
    text = re.sub(r"\s*Copyright\s*©?\s*SVNU\d*\s*$", "", text, flags=re.IGNORECASE)
    parts = [p.strip() for p in re.split(r"(?<=[.؟!])\s+", text) if p.strip()]
    seen = set()
    unique_parts = []
    for p in parts:
        if p not in seen:
            seen.add(p)
            unique_parts.append(p)
    cleaned = " ".join(unique_parts)
    return re.sub(r"\s+", " ", cleaned).strip()


def chunk_text(text, chunk_size=500, overlap=100):
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(text):
        end = start + chunk_size
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start += step
    return chunks


df = pd.read_csv(DATA_PATH)

df["University_clean"] = df["University"].fillna("").astype(str).str.strip()
df["Activity_Name_clean"] = df["Activity_Name"].fillna("").apply(clean_activity_text)
df["Title_clean"] = df["Title"].fillna("").apply(clean_activity_text)
df["Text_clean"] = df["Text"].fillna("").apply(clean_activity_text)
df["Faculty_clean"] = df["Faculty"].fillna("عام").astype(str).str.strip()
df["Category_clean"] = df["Category"].fillna("غير مصنف").astype(str).str.strip()

# Date contains academic-year labels such as 2018/2019, so keep it as text.
df["Date_clean"] = df["Date"].fillna("").astype(str).str.strip()
df["URL_clean"] = df["URL"].fillna("").astype(str).str.strip()
df["Label_Source_clean"] = df["Label_Source"].fillna("").astype(str).str.strip()
df["Needs_Review_clean"] = df["Needs_Review"].fillna("").astype(str).str.strip()

df_clean = df[df["Text_clean"].str.len() > 0].copy()
df_clean = df_clean.drop_duplicates(
    subset=["ID", "Title_clean", "Text_clean"]
).reset_index(drop=True)

df_clean["full_text"] = (
    df_clean["University_clean"]
    + " | Activity: " + df_clean["Activity_Name_clean"]
    + " | " + df_clean["Title_clean"]
    + " | Category: " + df_clean["Category_clean"]
    + " | Faculty: " + df_clean["Faculty_clean"]
    + " | Academic Year: " + df_clean["Date_clean"]
    + " | Content: " + df_clean["Text_clean"]
)

chunks_rows = []
for idx, row in df_clean.iterrows():
    pieces = chunk_text(row["full_text"], chunk_size=500, overlap=100)
    for c_idx, piece in enumerate(pieces):
        chunks_rows.append({
            "chunk_id": f"act_{row['ID']}_c{c_idx}",
            "ID": row["ID"],
            "University": row["University_clean"],
            "Activity_Name": row["Activity_Name_clean"],
            "Title": row["Title_clean"],
            "Category": row["Category_clean"],
            "Faculty": row["Faculty_clean"],
            "Date": row["Date_clean"],
            "URL": row["URL_clean"],
            "Label_Source": row["Label_Source_clean"],
            "Needs_Review": row["Needs_Review_clean"],
            "text": piece,
        })

chunks_df = pd.DataFrame(chunks_rows)
chunk_texts = chunks_df["text"].tolist()

embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
embeddings = embed_model.encode(
    chunk_texts,
    batch_size=32,
    show_progress_bar=False,
    normalize_embeddings=True,
)
embeddings = np.asarray(embeddings, dtype=np.float32)

tfidf = TfidfVectorizer(lowercase=True, token_pattern=r"(?u)\b\w+\b")
tfidf_matrix = tfidf.fit_transform(chunk_texts)


def keyword_search(query, top_k=5):
    q_vec = tfidf.transform([query])
    scores = (tfidf_matrix @ q_vec.T).toarray().ravel()
    top_idx = np.argsort(scores)[::-1][:top_k]
    return [
        {
            "chunk_id": chunks_df.loc[i, "chunk_id"],
            "ID": chunks_df.loc[i, "ID"],
            "University": chunks_df.loc[i, "University"],
            "Activity_Name": chunks_df.loc[i, "Activity_Name"],
            "Title": chunks_df.loc[i, "Title"],
            "Category": chunks_df.loc[i, "Category"],
            "Faculty": chunks_df.loc[i, "Faculty"],
            "Date": chunks_df.loc[i, "Date"],
            "URL": chunks_df.loc[i, "URL"],
            "Label_Source": chunks_df.loc[i, "Label_Source"],
            "Needs_Review": chunks_df.loc[i, "Needs_Review"],
            "score": float(scores[i]),
            "text": chunks_df.loc[i, "text"],
        }
        for i in top_idx
        if scores[i] > 0
    ]


def vector_search(query, top_k=5):
    q_emb = embed_model.encode([query], normalize_embeddings=True)
    q_emb = np.asarray(q_emb, dtype=np.float32).ravel()
    scores = embeddings @ q_emb
    top_idx = np.argsort(scores)[::-1][:top_k]
    return [
        {
            "chunk_id": chunks_df.loc[i, "chunk_id"],
            "ID": chunks_df.loc[i, "ID"],
            "University": chunks_df.loc[i, "University"],
            "Activity_Name": chunks_df.loc[i, "Activity_Name"],
            "Title": chunks_df.loc[i, "Title"],
            "Category": chunks_df.loc[i, "Category"],
            "Faculty": chunks_df.loc[i, "Faculty"],
            "Date": chunks_df.loc[i, "Date"],
            "URL": chunks_df.loc[i, "URL"],
            "Label_Source": chunks_df.loc[i, "Label_Source"],
            "Needs_Review": chunks_df.loc[i, "Needs_Review"],
            "score": float(scores[i]),
            "text": chunks_df.loc[i, "text"],
        }
        for i in top_idx
    ]


def svu_activities_search(query, top_k=3):
    kw_results = keyword_search(query, top_k=top_k)
    vec_results = vector_search(query, top_k=top_k)

    print(f"Query: {query}")
    print("\n--- Keyword Search ---")
    if not kw_results:
        print(f"No matching keyword results found for '{query}'.")
    else:
        for rank, r in enumerate(kw_results, start=1):
            print(f"{rank}. [{r['score']:.4f}] {r['chunk_id']} | {r['Title']} ({r['Category']} | {r['Faculty']} | {r['Date']})")
            print(f"   URL: {r['URL']}")
            print(f"   Needs Review: {r['Needs_Review']}")
            print(f"   {r['text'][:140]}...")

    print("\n--- Vector Search ---")
    for rank, r in enumerate(vec_results, start=1):
        print(f"{rank}. [{r['score']:.4f}] {r['chunk_id']} | {r['Title']} ({r['Category']} | {r['Faculty']} | {r['Date']})")
        print(f"   URL: {r['URL']}")
        print(f"   Needs Review: {r['Needs_Review']}")
        print(f"   {r['text'][:140]}...")

    return {
        "query": query,
        "keyword": kw_results,
        "vector": vec_results,
    }


if __name__ == "__main__":
    svu_activities_search("الملتقى الفني", top_k=5)

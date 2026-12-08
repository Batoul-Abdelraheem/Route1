"""
Phase Four: Answering & Evaluation
Task 15: Retrieval Pipeline Integration · Task 16: Question Answering (LLM)
Task 17: Grounding & Source Attribution · Task 18: Testing & Evaluation

المدخلات (جوه output/): chunks.json و embeddings.npy (المرحلة الثالثة) و knowledge_graph.json (المرحلة الثانية).
السكريبت بيعيد تحميل الملفات المحفوظة، فمش محتاج تشغّل المراحل اللي قبله في نفس الجلسة.

التشغيل (يعمل أمثلة + تقييم كامل ويحفظ ملفات CSV في output/):
    python phase4_answering.py

لو حد هيبني API: اعمل import للملف ده وناديلي الدالة
    from phase4_answering import grounded_answer
    grounded_answer("من منسق برنامج الصيدلة؟")
وبترجع dict فيه: question, answer, grounded, coverage, sources
"""
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

pd.set_option("display.max_colwidth", 100)
pd.set_option("display.width", 250)

# ======================================================================
# 0) Setup
# ======================================================================
try:
    import rank_bm25
except ImportError:
    rank_bm25 = None
try:
    import sentence_transformers as st
except ImportError:
    st = None

print("rank_bm25:", "تمام" if rank_bm25 else "مش متسطبة (هنستخدم SimpleBM25)")
print("sentence-transformers:", st.__version__ if st else "مش متسطبة (هنستخدم TF-IDF)")

CHUNKS_PATH = OUTPUT_DIR / "chunks.json"
EMBEDDINGS_PATH = OUTPUT_DIR / "embeddings.npy"
GRAPH_PATH = OUTPUT_DIR / "knowledge_graph.json"

for path in (CHUNKS_PATH, EMBEDDINGS_PATH):
    if not path.exists():
        raise FileNotFoundError(f"ملف مطلوب مش موجود: {path} (شغّل phase3_search.py الأول)")

with open(CHUNKS_PATH, encoding="utf-8") as f:
    chunks = json.load(f)
embeddings = np.load(EMBEDDINGS_PATH)

assert len(chunks) == len(embeddings), "chunks.json و embeddings.npy مش من نفس تشغيل Phase Three"
print("Chunks:", len(chunks), "| Embeddings:", embeddings.shape)


# ======================================================================
# Task 15: Retrieval Pipeline Integration
# ======================================================================
# ---------- 1.1) Normalization & Tokenization ----------
# نفس دوال Phase Three بالظبط، عشان الـ BM25 يطلّع نفس الترتيب.
def normalize_ar(text):
    text = str(text).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    text = re.sub(r"[ً-ْٰـ]", "", text)
    text = re.sub(r"[أإآ]", "ا", text).replace("ى", "ي")
    text = re.sub(r"(?<![ء-ي])عبد(?=ال)", "عبد ", text)         # عبدالرحمن = عبد الرحمن
    return " ".join(text.split()).lower()


STOP_WORDS = set(normalize_ar("""
في من على إلى الى عن مع و أو او ثم أن ان إن التي الذي الذين هو هي هم ما ماذا هل كل قد لا لم لن
هذا هذه ذلك تلك بين بعد قبل حتى كما أي اي كيف كم متى أين اين لماذا كان يكون تم يتم أحد به بها له لها
مين ايه إيه ازاي فين امتى عايز اللي بتاع بتاعت
""").split())


def tokenize_ar(text):
    tokens = []
    for t in re.findall(r"[ء-ي]+|[a-z]+|\d+", normalize_ar(text)):
        if t in STOP_WORDS:
            continue
        t = re.sub(r"^(?:وال|بال|كال|فال|لل|ال)(?=\w{2,})", "", t)
        if t.endswith("ة"):
            t = t[:-1] + "ه"
        if t:
            tokens.append(t)
    return tokens


passages = [f'{c["title"]}\n{c["text"]}' for c in chunks]

# ---------- 1.2) Keyword Search (BM25) ----------
# العنوان جوه الـ passage، وبنضيفه مرة كمان عشان ياخد وزن أعلى (زي Phase Three)
corpus = [tokenize_ar(c["title"] + " " + p) for c, p in zip(chunks, passages)]

if rank_bm25:
    bm25 = rank_bm25.BM25Okapi(corpus)
else:
    class SimpleBM25:                      # نسخة احتياطية لو rank_bm25 مش متسطبة
        def __init__(self, docs, k1=1.5, b=0.75):
            self.tf = [Counter(d) for d in docs]
            self.lengths = np.array([len(d) for d in docs], dtype=float)
            self.avg_length = max(self.lengths.mean(), 1.0)
            df = Counter(t for d in self.tf for t in d)
            self.idf = {t: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for t, n in df.items()}
            self.k1, self.b = k1, b

        def get_scores(self, query):
            norm = self.k1 * (1 - self.b + self.b * self.lengths / self.avg_length)
            scores = np.zeros(len(self.tf))
            for t in query:
                freq = np.array([d[t] for d in self.tf], dtype=float)
                scores += self.idf.get(t, 0) * freq * (self.k1 + 1) / (freq + norm + 1e-12)
            return scores

    bm25 = SimpleBM25(corpus)
    print("بنستخدم SimpleBM25")


def result(i, score):
    c = chunks[i]
    return {"chunk_id": c["chunk_id"], "record_id": c["record_id"], "score": round(float(score), 6),
            "title": c["title"], "url": c.get("url") or "", "text": c["text"]}


def keyword_search(query, k=5):
    scores = bm25.get_scores(tokenize_ar(query))
    order = np.argsort(scores)[::-1][:k]
    return [result(i, scores[i]) for i in order if scores[i] > 0]


def show(results):
    return pd.DataFrame(results, columns=["chunk_id", "score", "title", "url"])


# ---------- 1.3) Vector Search ----------
MODEL_NAME = "intfloat/multilingual-e5-base"
vector_backend, model, vectorizer = None, None, None

if st is not None:
    try:
        candidate = st.SentenceTransformer(MODEL_NAME)
        probe = candidate.encode(["query: اختبار"], normalize_embeddings=True,
                                 convert_to_numpy=True, show_progress_bar=False)
        if probe.shape[1] == embeddings.shape[1]:
            model, vector_backend = candidate, "e5"
    except Exception as e:
        print("تعذر تحميل E5:", type(e).__name__)

if vector_backend is None:
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    rebuilt = vectorizer.fit_transform(passages).toarray()
    if rebuilt.shape != embeddings.shape:
        raise ValueError("تعذر مطابقة الـ embeddings مع E5 أو TF-IDF. "
                         "تأكد إن chunks.json و embeddings.npy من نفس تشغيل Phase Three.")
    vector_backend = "tfidf-fallback"
    print("⚠️ بنستخدم TF-IDF بديل: ده مش بحث بالمعنى.")

QUERY_VECTOR_CACHE = {}


def embed_query(query):
    key = normalize_ar(query)
    if key not in QUERY_VECTOR_CACHE:
        if vector_backend == "e5":
            QUERY_VECTOR_CACHE[key] = model.encode(["query: " + query], normalize_embeddings=True,
                                                   convert_to_numpy=True, show_progress_bar=False)
        else:
            QUERY_VECTOR_CACHE[key] = vectorizer.transform([query]).toarray()
    return QUERY_VECTOR_CACHE[key]


def vector_search(query, k=5):
    q = np.asarray(embed_query(query))[0]
    sims = embeddings @ q / (np.linalg.norm(embeddings, axis=1) * np.linalg.norm(q) + 1e-12)
    return [result(i, sims[i]) for i in np.argsort(sims)[::-1][:k]]


print("Vector backend:", vector_backend)


# ---------- 1.4) Hybrid Search (RRF) ----------
# دمج ترتيب الـ Keyword مع الـ Vector: مجموع 1 / (60 + rank).
def hybrid_search(query, k=5, candidates=10, c=60):
    scores, found = {}, {}
    for ranked in (keyword_search(query, candidates), vector_search(query, candidates)):
        for rank, item in enumerate(ranked, 1):
            cid = item["chunk_id"]
            scores[cid] = scores.get(cid, 0) + 1 / (c + rank)
            found[cid] = item
    best = sorted(scores, key=scores.get, reverse=True)[:k]
    return [{**found[cid], "score": round(scores[cid], 6)} for cid in best]


# ---------- 1.5) Graph Search ----------
# بنربط كل Record بالكيانات اللي طلعتها المرحلة الثانية، ونرتب الـ Records حسب تطابق كلمات السؤال مع أسماء الكيانات.
# ده entity-to-record retrieval، مش Multi-hop traversal.
record_entities = {}
if GRAPH_PATH.exists():
    with open(GRAPH_PATH, encoding="utf-8") as f:
        graph_data = json.load(f)
    for node in graph_data.get("nodes", []):
        if node.get("type") not in ("CVSection", "AdmissionSystem"):
            for rid in node.get("sources", []):
                record_entities.setdefault(rid, []).append(node.get("name", ""))
    print("تم تحميل كيانات من Knowledge Graph:", len(record_entities), "record")
else:
    print("knowledge_graph.json مش موجود: Graph Search هيرجع نتايج فاضية.")


def graph_search(query, k=5):
    query_tokens = set(tokenize_ar(query))
    entity_scores = {}
    for rid, ents in record_entities.items():
        for ent in ents:
            overlap = len(query_tokens & set(tokenize_ar(ent)))
            if overlap:
                entity_scores[rid] = max(entity_scores.get(rid, 0), overlap / max(len(query_tokens), 1))
    found = [result(i, entity_scores[c["record_id"]])
             for i, c in enumerate(chunks) if c["record_id"] in entity_scores]
    found.sort(key=lambda x: x["score"], reverse=True)
    return found[:k]


# ---------- 1.6) Query Router ----------
# الأسئلة العلاقية (مين / مدير / منسق / رئيس...) بتروح على Graph + Hybrid، والباقي على Hybrid بس.
# المطابقة بالكلمة الكاملة، عشان "من" متتلقطش جوه كلمات تانية.
GRAPH_KEYWORDS = ["من", "مين", "مدير", "منسق", "رئيس", "نائب", "يتبع", "تابع", "مسؤول", "علاقة", "يرأس", "يشرف"]

_GRAPH_RX = re.compile(
    r"(?<![ء-ي])[وف]?(?:" + "|".join(re.escape(normalize_ar(w)) for w in GRAPH_KEYWORDS) + r")(?![ء-ي])"
)


def route_query(query):
    return "both" if _GRAPH_RX.search(normalize_ar(query)) else "hybrid"


# ---------- 1.7) Result Merging & Deduplication ----------
# دمج بـ RRF مع chunk_id كمفتاح عشان نفس الـ chunk ميتكررش.
def merge_results(result_lists, c=60):
    scores, found = {}, {}
    for ranked in result_lists:
        for rank, item in enumerate(ranked, 1):
            cid = item["chunk_id"]
            scores[cid] = scores.get(cid, 0) + 1 / (c + rank)
            found[cid] = item
    merged = [{**found[cid], "rrf_score": scores[cid]} for cid in scores]
    return sorted(merged, key=lambda x: x["rrf_score"], reverse=True)


# ---------- 1.8) Re-ranking ----------
# مزيج من درجة الـ RRF ودرجة التداخل اللفظي مع السؤال (baseline، ممكن يتطور بـ Cross-Encoder).
def rerank_results(query, results):
    query_tokens = set(tokenize_ar(query))
    reranked = []
    for item in results:
        text_tokens = set(tokenize_ar(item["title"] + " " + item["text"]))
        lexical = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
        base = item.get("rrf_score", item.get("score", 0))
        reranked.append({**item, "rerank_score": 0.7 * base + 0.3 * lexical})
    return sorted(reranked, key=lambda x: x["rerank_score"], reverse=True)


# ---------- 1.9) Integrated Retrieval ----------
# الـ function الأساسية: بتختار المسار، وتدمج النتايج، وتعيد الترتيب.
def retrieve(query, k=5, candidates=10):
    hybrid_results = hybrid_search(query, k=candidates, candidates=candidates)
    if route_query(query) == "both":
        combined = merge_results([graph_search(query, k=candidates), hybrid_results])
    else:
        combined = merge_results([hybrid_results])
    return rerank_results(query, combined)[:k]


# ======================================================================
# Task 16: Question Answering (LLM)
# ======================================================================
# ---------- 2.1) إعداد الـ LLM ----------
from langchain_google_genai import ChatGoogleGenerativeAI

GOOGLE_API_KEY = "AQ.Ab8RN6Jk6dNcIdyUDTo3M2aiLhSeEXQiFsqsBaHTiojbbveV5A"
LLM_MODEL = "gemini-3.5-flash-lite"

llm = ChatGoogleGenerativeAI(model=LLM_MODEL, google_api_key=GOOGLE_API_KEY, temperature=0)
print("LLM initialized:", LLM_MODEL)


def to_text(resp):
    """الموديلات الجديدة ساعات بترجع content كـ list مش string"""
    c = resp.content
    if isinstance(c, str):
        return c
    return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in c)


def call_llm(prompt, retries=3, wait=5):
    """بنعيد المحاولة لو حصل rate limit أو انقطاع مؤقت."""
    for attempt in range(1, retries + 1):
        try:
            return to_text(llm.invoke(prompt)).strip()
        except Exception as e:
            if attempt == retries:
                raise
            print(f"محاولة {attempt} فشلت ({type(e).__name__}): هنعيد بعد {wait * attempt} ثانية")
            time.sleep(wait * attempt)


# ---------- 2.2) Context Preparation ----------
# بنجهز النصوص المسترجعة، ونحافظ على chunk_id و url لكل جزء.
def prepare_context(results, max_chunks=5):
    return [{"chunk_id": r["chunk_id"], "record_id": r["record_id"], "title": r["title"],
             "text": r["text"], "url": r.get("url") or ""} for r in results[:max_chunks]]


def format_context(context):
    return "\n\n".join(f'[{d["chunk_id"]}] {d["title"]}\n{d["text"]}' for d in context)


# ---------- 2.3) Answer Generation ----------
# - الـ prompt بالعربي، وبيلزم الموديل يجاوب من الـ Context بس.
# - لو المعلومة مش موجودة، لازم يكتب جملة الرفض المحددة INSUFFICIENT بالظبط.
# - بنطلب منه يكتب chunk_id بعد كل معلومة، عشان المصادر النهائية تكون اللي استخدمها فعلًا.
INSUFFICIENT = "لا توجد معلومات كافية"

PROMPT_TEMPLATE = """أنت مساعد للإجابة عن أسئلة تخص جامعة جنوب الوادي الأهلية.
أجب عن السؤال بالاعتماد على النصوص المرفقة فقط، ولا تستخدم أي معلومة من خارجها.

القواعد:
1. اكتب الإجابة بالعربية، بشكل مختصر ومباشر.
2. لا تضف أي اسم أو رقم أو معلومة غير مكتوبة في النصوص.
3. بعد كل معلومة اكتب رقم النص الذي أخذتها منه بين قوسين مربعين، مثل [rec_001_c1].
4. إذا لم تكفِ النصوص للإجابة عن السؤال، اكتب هذه الجملة فقط بدون أي إضافة: {insufficient}

السؤال:
{question}

النصوص:
{context}

الإجابة:"""


def split_citations(text):
    """بيفصل الإجابة النضيفة عن أرقام الـ chunks اللي الموديل ذكرها."""
    cited = list(dict.fromkeys(re.findall(r"rec_\d+_c\d+", text)))
    clean = re.sub(r"\[[^\]]*rec_\d+_c\d+[^\]]*\]", "", text)
    clean = re.sub(r"rec_\d+_c\d+", "", clean)
    clean = re.sub(r"[ \t]+([،.؟!:])", r"\1", clean)
    clean = re.sub(r"[ \t]{2,}", " ", clean).strip()
    return clean, cited


def generate_answer(question, context):
    prompt = PROMPT_TEMPLATE.format(insufficient=INSUFFICIENT, question=question,
                                    context=format_context(context))
    raw = call_llm(prompt)
    text, cited = split_citations(raw)
    valid_ids = {d["chunk_id"] for d in context}
    return {"raw": raw, "text": text, "cited_ids": [c for c in cited if c in valid_ids]}


def answer(query, k=5):
    context = prepare_context(retrieve(query, k=k), max_chunks=k)
    gen = generate_answer(query, context)
    return {"question": query, "answer": gen["text"], "cited_ids": gen["cited_ids"],
            "context": context, "raw": gen["raw"]}


# ======================================================================
# Task 17: Grounding & Source Attribution
# ======================================================================
# ---------- 3.1) Grounding Validation ----------
# فحص مبدئي: بيقيس تغطية كلمات الإجابة داخل الـ Context (العناوين والنصوص)،
# وبيتأكد إن الأرقام المذكورة موجودة فيه. ده مش بيثبت لوحده صحة المعنى أو الاستلزام الدلالي.
def is_refusal(text):
    return normalize_ar(INSUFFICIENT) in normalize_ar(text or "")


def grounding_check(generated_answer, context, min_coverage=0.8):
    empty = {"ok": False, "coverage": 0.0, "numbers_ok": False}
    if not context or not generated_answer or is_refusal(generated_answer):
        return empty

    evidence = normalize_ar(" ".join(f'{d["title"]} {d["text"]}' for d in context))
    answer_norm = normalize_ar(generated_answer)

    answer_tokens = set(tokenize_ar(generated_answer))
    if not answer_tokens:
        return empty
    coverage = len(answer_tokens & set(tokenize_ar(evidence))) / len(answer_tokens)

    num = r"\d+(?:[.,]\d+)?"
    numbers_ok = set(re.findall(num, answer_norm)).issubset(set(re.findall(num, evidence)))

    return {"ok": coverage >= min_coverage and numbers_ok,
            "coverage": round(coverage, 3), "numbers_ok": numbers_ok}


def validate_grounding(generated_answer, context, min_coverage=0.8):
    return grounding_check(generated_answer, context, min_coverage)["ok"]


# ---------- 3.2) Source Attribution ----------
# بنرجع المصادر من غير تكرار لنفس الـ chunk.
def get_sources(context):
    sources, seen = [], set()
    for doc in context:
        key = (doc.get("url", ""), doc["chunk_id"])
        if key in seen:
            continue
        seen.add(key)
        sources.append({"title": doc["title"], "url": doc.get("url", ""), "chunk_id": doc["chunk_id"]})
    return sources


# ---------- 3.3) Final Grounded Answer ----------
# الـ Output النهائي: الإجابة، حالة التحقق، ونسبة التغطية، والمصادر (اللي الموديل استشهد بيها).
# لو فشل التحقق أو الموديل رفض الإجابة، بنرجع رسالة عدم كفاية المعلومات.
def grounded_answer(query, k=5, min_coverage=0.8):
    r = answer(query, k=k)
    check = grounding_check(r["answer"], r["context"], min_coverage)

    used = [d for d in r["context"] if d["chunk_id"] in r["cited_ids"]] or r["context"]
    return {
        "question": query,
        "answer": r["answer"] if check["ok"] else INSUFFICIENT,
        "grounded": bool(check["ok"]),
        "coverage": check["coverage"],
        "sources": get_sources(used) if check["ok"] else [],
    }


def ask(question, k=5):
    r = grounded_answer(question, k=k)
    print("السؤال:", r["question"])
    print("الإجابة:", r["answer"])
    print("متحقق منها:", r["grounded"], "| التغطية:", r["coverage"])
    for s in r["sources"]:
        print("  -", s["title"], "|", s["url"] or "—", f'({s["chunk_id"]})')


# ======================================================================
# Task 18: Testing & Evaluation
# ======================================================================
# ---------- 4.1) Evaluation Dataset ----------
# الأسئلة القابلة للإجابة هي أسئلة CHECK من Phase Three (الـ gold_title مطابق لعناوين السجلات).
# أسئلة الـ no-answer لازم تكون خارج نطاق الداتا: راجع إن إجاباتها مش موجودة فعلًا قبل اعتماد النتايج.
EVAL_QUESTIONS = [
    {"question": "من منسق برنامج الصيدلة؟",
     "gold_title": "عبد الفتاح حسن محمد أبو الحسن - برنامج الصيدلة"},
    {"question": "شروط القبول في برنامج الهندسة",
     "gold_title": "نظام القبول - برنامج الهندسة"},
    {"question": "عدد الساعات المعتمدة في طب الأسنان",
     "gold_title": "نظام القبول - برنامج طب الفم والأسنان"},
    {"question": "ما تخصصات برنامج الحاسبات والذكاء الاصطناعي؟",
     "gold_title": "نظام القبول - برنامج الحاسبات والذكاء الاصطناعي"},
    {"question": "مدة الدراسة في التمريض",
     "gold_title": "نظام القبول - برنامج التمريض"},
    {"question": "من نائب رئيس الجامعة؟",
     "gold_title": "نائب رئيس الجامعة الأكاديمي: محمد اسماعيل احمد عبد الكريم"},
    {"question": "الجوائز العلمية التي حصل عليها رئيس الجامعة",
     "gold_title": "الجوائز العلمية"},
    {"question": "الكتب التي ألفها",
     "gold_title": "الكتب المؤلفة"},
    {"question": "من مدير مركز التطوير الوظيفي؟",
     "gold_title": "مدير المركز: محمد عمران خليفة"},
    {"question": "من منسق التدريب في المركز؟",
     "gold_title": "منسق التدريب: سمية محمد يوسف"},
    {"question": "من مدير رعاية الطلاب؟",
     "gold_title": "مدير رعاية الطلاب: أحمد وحيد طه"},
]

NO_ANSWER_QUESTIONS = [
    "ما مصاريف برنامج الفضاء؟",
    "ما ترتيب الجامعة عالميا في تصنيف QS؟",
    "من هو عميد كلية الحقوق؟",
    "ما موعد امتحانات الفصل الدراسي الأول؟",
]


# ---------- 4.2) Retrieval Metrics ----------
# Hit@K وMRR وPrecision@K وRecall@K. المستند المرجعي هو اللي عنوانه = gold_title.
def evaluate_retriever(search_function, dataset, k=5):
    if not dataset:
        return {f"Hit@{k}": np.nan, "MRR": np.nan, f"Precision@{k}": np.nan, f"Recall@{k}": np.nan}

    hits, rr, precisions, recalls = [], [], [], []
    for item in dataset:
        results = search_function(item["question"], k=k)
        relevant = [r for r in results if r["title"] == item["gold_title"]]
        rank = next((i for i, r in enumerate(results, 1) if r["title"] == item["gold_title"]), 0)
        total_relevant = sum(1 for c in chunks if c["title"] == item["gold_title"])

        hits.append(int(bool(relevant)))
        rr.append(1 / rank if rank else 0)
        precisions.append(len(relevant) / k)
        recalls.append(len({r["chunk_id"] for r in relevant}) / total_relevant if total_relevant else 0)

    return {f"Hit@{k}": float(np.mean(hits)), "MRR": float(np.mean(rr)),
            f"Precision@{k}": float(np.mean(precisions)), f"Recall@{k}": float(np.mean(recalls))}


# ---------- 4.3) Grounding Evaluation ----------
# بنشغّل الـ LLM على الأسئلة القابلة للإجابة وعلى أسئلة الـ no-answer.
# لو حصل خطأ في الـ API لسؤال، بنسجله في عمود error وبنستبعده من النسب (مش بنحسبه رفض).
# ملحوظة: الـ Grounding Accuracy بتقيس قبول/رفض الإجابة، مش صحة الإجابة نفسها.
def run_grounding(question, expected_doc, expected_answerable):
    row = {"question": question, "expected_answer_document": expected_doc,
           "expected_answerable": expected_answerable,
           "answer": None, "grounded": None, "coverage": None, "sources_count": 0, "error": None}
    try:
        r = grounded_answer(question)
        row.update(answer=r["answer"], grounded=r["grounded"],
                   coverage=r["coverage"], sources_count=len(r["sources"]))
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {e}"[:200]
    return row


def run_evaluation():
    """بيشغّل التقييم الكامل ويحفظ ملفات CSV + رسم في output/"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # تأكيد إن كل gold_title موجود فعلًا في الـ chunks
    chunk_titles = {c["title"] for c in chunks}
    missing = [q["gold_title"] for q in EVAL_QUESTIONS if q["gold_title"] not in chunk_titles]
    assert not missing, f"gold_title مش موجودة في chunks.json: {missing}"
    print("Answerable questions:", len(EVAL_QUESTIONS))
    print("No-answer questions:", len(NO_ANSWER_QUESTIONS))

    # مقارنة طرق الاسترجاع: Keyword وVector وHybrid وIntegrated على نفس الأسئلة
    methods = {"Keyword": keyword_search, "Vector": vector_search,
               "Hybrid": hybrid_search, "Integrated": retrieve}
    evaluation_df = pd.DataFrame([
        {"Method": name, **evaluate_retriever(fn, EVAL_QUESTIONS, k=5)}
        for name, fn in methods.items()
    ])
    print("\n=== Retrieval Evaluation ===")
    print(evaluation_df.round(3).to_string())

    evaluation_df.set_index("Method")[["Hit@5", "MRR", "Precision@5", "Recall@5"]].plot(
        kind="bar", figsize=(12, 5), ylim=(0, 1), title="Retrieval Methods Evaluation")
    plt.ylabel("Score")
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "phase_four_retrieval_evaluation.png", dpi=150)
    plt.close()

    # Grounding
    grounding_rows = [run_grounding(q["question"], q["gold_title"], True) for q in EVAL_QUESTIONS]
    grounding_rows += [run_grounding(q, None, False) for q in NO_ANSWER_QUESTIONS]
    grounding_df = pd.DataFrame(grounding_rows)
    print("\n=== Grounding Results ===")
    print(grounding_df.to_string())

    ok_rows = grounding_df[grounding_df["error"].isna()].copy()
    ok_rows["grounded"] = ok_rows["grounded"].astype(bool)
    ans_rows = ok_rows[ok_rows["expected_answerable"]]
    no_rows = ok_rows[~ok_rows["expected_answerable"]]

    final_report = pd.DataFrame([{
        "Total Questions": len(grounding_df),
        "Answerable Questions": len(EVAL_QUESTIONS),
        "No-answer Questions": len(NO_ANSWER_QUESTIONS),
        "LLM Errors": int(grounding_df["error"].notna().sum()),
        "Grounded Answer Rate (answerable)": ans_rows["grounded"].mean() if len(ans_rows) else np.nan,
        "Correct Rejection Rate (no-answer)": (~no_rows["grounded"]).mean() if len(no_rows) else np.nan,
    }])
    print("\n=== Final Report ===")
    print(final_report.round(3).T.to_string())

    # Error Analysis: الأسئلة اللي أي Retriever مطلعش فيها المستند المرجعي ضمن أفضل 5 نتايج
    errors = []
    for name, fn in methods.items():
        for item in EVAL_QUESTIONS:
            results = fn(item["question"], k=5)
            if not any(r["title"] == item["gold_title"] for r in results):
                errors.append({"Method": name, "Question": item["question"],
                               "Expected": item["gold_title"], "Retrieved": [r["title"] for r in results]})
    error_df = pd.DataFrame(errors, columns=["Method", "Question", "Expected", "Retrieved"])
    print("\nNumber of retrieval errors:", len(error_df))
    print(error_df.to_string())

    # حفظ المخرجات
    evaluation_df.to_csv(OUTPUT_DIR / "phase_four_retrieval_evaluation.csv", index=False, encoding="utf-8-sig")
    grounding_df.to_csv(OUTPUT_DIR / "phase_four_grounding_results.csv", index=False, encoding="utf-8-sig")
    error_df.to_csv(OUTPUT_DIR / "phase_four_error_analysis.csv", index=False, encoding="utf-8-sig")
    final_report.to_csv(OUTPUT_DIR / "phase_four_final_report.csv", index=False, encoding="utf-8-sig")
    print("\nتم حفظ ملفات التقييم في:", OUTPUT_DIR)


# ملاحظات قبل اعتماد النتائج:
# 1. Graph Search: بيستفيد من الكيانات المرتبطة بالـ Records، لكنه مش Multi-hop traversal.
# 2. Grounding: التحقق lexical/number-based، مش ضمان دلالي كامل. لو الإجابات الصحيحة بتترفض كتير،
#    شوف عمود coverage وعدّل min_coverage.
# 3. Re-ranking: الترتيب baseline بسيط، ودرجة التداخل اللفظي وزنها أكبر عمليًا من الـ RRF.
#    قارن Integrated مع Hybrid في الجدول قبل ما تعتمده.
# 4. أسئلة no-answer: اتأكد يدويًا إن إجاباتها مش موجودة في الداتا.
if __name__ == "__main__":
    ask("من مدير برنامج الحاسبات")

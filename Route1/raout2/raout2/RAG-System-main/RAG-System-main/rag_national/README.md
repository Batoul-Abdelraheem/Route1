# RAG الجامعة الأهلية

هذه نسخة مستقلة تستخدم بيانات `rag_national/data/` وفهرس ChromaDB داخل `rag_national/chroma_db/` فقط.

من جذر المشروع وبعد تفعيل بيئة Conda `svu_rag`:

```bash
python -m rag_national.build_index
python -m rag_national.api
```

الخدمة تعمل افتراضياً على المنفذ `8002`، وendpoint الإجابة هو `POST /ask`:

```bash
curl -X POST http://localhost:8002/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"ما شروط التقديم لكلية الطب؟"}'
```

التوثيق التفاعلي: `http://localhost:8002/docs`.

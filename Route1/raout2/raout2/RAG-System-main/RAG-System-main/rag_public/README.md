# RAG الجامعة الحكومية

هذه نسخة مستقلة تستخدم بيانات `rag_public/data/` وفهرس ChromaDB داخل `rag_public/chroma_db/` فقط.

من جذر المشروع وبعد تفعيل بيئة Conda `svu_rag`:

```bash
python -m rag_public.build_index
python -m rag_public.api
```

الخدمة تعمل افتراضياً على المنفذ `8001`، وendpoint الإجابة هو `POST /ask`:

```bash
curl -X POST http://localhost:8001/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"ما شروط التقديم لكلية الطب؟"}'
```

التوثيق التفاعلي: `http://localhost:8001/docs`.

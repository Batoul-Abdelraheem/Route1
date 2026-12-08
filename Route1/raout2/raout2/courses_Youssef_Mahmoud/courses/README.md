# Courses API — دليل سريع

API بيرجّع **المصادر** (مواد/مقررات) من اللوائح الرسمية لجامعتين:
جنوب الوادي الأهلية (svnu) وجنوب الوادي الحكومية — قنا (svu).
مفيش LLM جواه ومش محتاج أي مفتاح: بيرجّع السياق اللي الـ LLM بتاعكم يكتب منه الإجابة.

---

## 1) التشغيل

```bash
pip install -r requirements.txt
uvicorn svnu_api:app --port 8001
```

أو:

```bash
python svnu_api.py        # بيشتغل على بورت 8000
```

المحتاج جوه الفولدر:
`svnu_api.py`, `search.py`, `embed.py`, `svnu_courses.jsonl`, `qena_courses.jsonl`,
`data/chunks.json`, `data/embeddings.npy`

أول تشغيل بينزّل موديل الـ embeddings (Xenova/multilingual-e5-small) مرة واحدة.

---

## 2) الـ endpoint

- **Method:** `POST`
- **Path:** `/ask`
- **Content-Type:** `application/json`

---

## 3) شكل الـ Request

```json
{
  "question": "مواد سنة تالتة ذكاء اصطناعي",
  "history": [],
  "university": "ahli"
}
```

| الحقل | نوعه | إلزامي | معناه |
|---|---|---|---|
| `question` | string | أيوه | سؤال المستخدم |
| `history` | list | لا | رسائل سابقة بالشكل `[{"role":"user","content":"..."}]` — بتستخدم عشان المستوى/الكلية يفضلوا محفوظين |
| `university` | string | لا | `"ahli"` أو `"gov"` أو `""` (يسيبها هو يحدد) |

---

## 4) شكل الـ Response

```json
{
  "university": "ahli",
  "university_name": "South Valley National University (Ahlia, private)",
  "context": "EXACT COURSE LIST (complete, from the university data):\n... AI301 | Artificial Intelligence | hours: 3 | prerequisites: CS211 ...",
  "clarify": null
}
```

| الحقل | معناه |
|---|---|
| `university` | `ahli` / `gov` / `null` |
| `university_name` | اسم الجامعة |
| `context` | **المواد/السياق** اللي الـ LLM يكتب منه الإجابة |
| `clarify` | لو مش فاهم السؤال: نص سؤال توضيحي تبعته للمستخدم. غير كده `null` |

> مفيش حقل "answer". الـ API استرجاع بس. لو عايزين إجابة جاهزة، الـ LLM بتاعكم ياخد
> `context` ويكتب منه، ولو `clarify` مش `null` اعرضوه للمستخدم كأزرار/سؤال بدل ما تكمّلوا.

---

## 5) مثال curl شغال

```bash
curl -X POST http://127.0.0.1:8001/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"مواد سنة تالتة ذكاء اصطناعي","history":[],"university":"ahli"}'
```

---

## 6) لما مفيش إجابة

`context` بيبقى `""` و `clarify` بيبقى `null`. ساعتها قولوا للمستخدم إن البيانات مش موجودة.

مثال على `clarify`: السؤال "مواد ذكاء اصطناعي" من غير مستوى بيرجّع
`"clarify": "تحب مواد أنهي مستوى؟ (المستوى الأول / الثاني / الثالث / الرابع)"`.

---

## 7) مفتاح / .env

مش مطلوب. الـ API مفيهوش أي مفتاح ولا بيقرا `.env`.
(المفتاح الوحيد في المشروع بتاع الـ LLM، وده برّه الـ API.)

---

## 8) بيجاوب على إيه

أسئلة عن **مواد ومقررات كليات** الجامعتين (سنة/مستوى، ترم، ساعات، prerequisites،
البرنامج واللائحة) من اللوائح الرسمية.

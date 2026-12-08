# SVU & SVNU Admissions RAG System

نظام RAG ثنائي اللغة (العربية والإنجليزية) للإجابة عن أسئلة القبول في جامعة جنوب الوادي الحكومية (SVU) والأهلية (SVNU)، إضافةً إلى بيانات Study in Egypt.

## هيكل المشروع

```text
app/       واجهة FastAPI
rag/       مراحل التحميل والتقسيم والفهرسة والاسترجاع والتوليد
scripts/   بناء الفهرس والتقييم وأدوات التشغيل
tests/     اختبارات المشروع
rag_public/    RAG مستقل للحكومي (بيانات وفهرس وendpoint خاص)
rag_national/  RAG مستقل للأهلي (بيانات وفهرس وendpoint خاص)
data/          النسخة المشتركة المستخدمة من API الجذر
docs/      أدلة التشغيل وتحديث البيانات
```

نفّذ أوامر `python -m ...` من جذر المشروع.

يمر السؤال بمراحل التحميل والتقسيم والتضمين والفهرسة في ChromaDB والاسترجاع ثم توليد الإجابة عبر Gemini. يمكن تشغيل الاسترجاع بطريقتين:

الإعداد الافتراضي لهذا المشروع هو الاسترجاع الدلالي باستخدام `intfloat/multilingual-e5-base`. يستخدم النظام BM25 كخيار احتياطي عندما لا يتوفر موديل التضمين المحلي أو مكتبة `sentence-transformers`؛ ولا يدمج الطريقتين إلا عند تفعيل `HYBRID_SEARCH=true`.

بيانات الحكومي والأهلي محفوظة في `data/public/` و`data/national/`. ملفات «ادرس في مصر» المشتركة موجودة في المجلدين لأن سجلاتها تنطبق على نوعي الجامعة. عند بناء الفهرس، يقرأ النظام ملفات JSON في المجلدات الفرعية ويجمعها في الفهرس، ثم تقيد مسارات `/ask/public` و`/ask/national` النتائج بنوع الجامعة.

للتشغيل كخدمتين مستقلتين، استخدم `rag_public/` للحكومي على المنفذ 8001 و`rag_national/` للأهلي على المنفذ 8002. لكل خدمة مجلد بيانات وفهرس خاص بها وendpoint باسم `/ask`. راجع README داخل كل مجلد لأوامر البناء والتشغيل.

- **BM25:** قواعد لغوية واسترجاع نصي، من دون موديل تضمين. يُستخدم إذا لم يوجد موديل محلي أو إذا لم تُثبت مكتبة `sentence-transformers`. يمكن بناء الفهرس بهذا الوضع.
- **دلالي:** Sentence Transformers مع `intfloat/multilingual-e5-base`، ويتطلب تثبيت `requirements.txt` والموديل. يُحمّل تلقائيًا عند وجودهما.

## التثبيت والتشغيل

يتطلب Python 3.10 أو أحدث.

### باستخدام بيئة Conda

ملف `environment.yml` يثبت المتطلبات الكاملة اللازمة للموديل الدلالي:

```bash
conda env create -f environment.yml
conda activate svu_rag
python -m scripts.build_index
python -m app.api
```

إذا كانت بيئة `svu_rag` موجودة بالفعل، ابدأ من `conda activate svu_rag`.

### الوضع الخفيف

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements-lite.txt
cp .env.example .env            # Windows: copy .env.example .env
# أضف مفتاح Gemini إلى .env لاستخدام /ask
python -m scripts.build_index
python -m app.api
```

### الوضع الدلالي

ثبت المتطلبات الكاملة بدل الخفيفة، ثم اسمح بتنزيل الموديل عند بناء الفهرس (أو ضع الموديل محليًا في المسار المحدد):

```bash
pip install -r requirements.txt
ALLOW_MODEL_DOWNLOAD=true python -m scripts.build_index
python -m app.api
```

يُحفظ الموديل في `models/multilingual-e5-base`. بعد تنزيله مرة، يمكن إعادة بناء الفهرس من دون `ALLOW_MODEL_DOWNLOAD=true`.

يعيد `python -m scripts.build_index` بناء الفهرس بالكامل. استخدم `python -m scripts.build_index --append` لإضافة/تحديث سجلات البيانات من دون حذف السجلات القديمة؛ إذا حذفت بيانات من المصدر، نفّذ إعادة بناء كاملة لإزالة سجلاتها من الفهرس.

### Docker

```bash
cp .env.example .env
# أضف GEMINI_API_KEY إلى .env
docker compose up --build
```

يبني Docker صورة خفيفة، ويُنشئ الفهرس عند بدء الخدمة إذا كان فارغًا. لتغيير ذلك اضبط `AUTO_BUILD_INDEX=false` في `.env`، ثم أنشئ الفهرس يدويًا.

التوثيق التفاعلي: `http://localhost:8001/docs`.

## API

| المسار | الوظيفة |
|---|---|
| `GET /health` | حالة الخدمة والفهرس وإعدادات الموديل |
| `GET /stats` | إحصاءات البيانات المفهرسة |
| `POST /retrieve` | إرجاع المقاطع المسترجعة من دون Gemini |
| `POST /retrieve/public` | الاسترجاع من بيانات الجامعة الحكومية فقط |
| `POST /retrieve/national` | الاسترجاع من بيانات الجامعة الأهلية فقط |
| `POST /ask` | إجابة كاملة، مع دعم اختياري لسجل المحادثة |
| `POST /ask/public` | إجابة من بيانات الجامعة الحكومية فقط |
| `POST /ask/national` | إجابة من بيانات الجامعة الأهلية فقط |
| `POST /ask/stream` | بث الإجابة كنص عادي |

مثال:

```bash
curl -X POST http://localhost:8001/ask \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <API_KEY إذا كان مفعّلًا>" \
  -d '{"question":"ازاي اقدم في كلية الطب الأهلية؟","history":[]}'
```

لإجبار الاستعلام على بيانات جامعة بعينها، استخدم أحد المسارين التاليين؛ لا تحتاج لإرسال `university_type` في جسم الطلب:

```bash
curl -X POST http://localhost:8001/ask/public \
  -H "Content-Type: application/json" \
  -d '{"question":"ما شروط التقديم لكلية الطب؟"}'

curl -X POST http://localhost:8001/ask/national \
  -H "Content-Type: application/json" \
  -d '{"question":"ما شروط التقديم لكلية الطب؟"}'
```

أرسل `X-API-Key` عند ضبط `API_KEY`. ويمكن إرسال مفتاح Gemini للطلب عبر `X-Gemini-API-Key` بدل تخزينه في الخادم. يصنف `/ask` الرد بحقل `out_of_scope`: تكون قيمته `true` إذا لم يسترجع النظام سياقًا مناسبًا أو لم يجد Gemini الإجابة في السياق، ويعيد حينها رسالة عدم العثور مع `grounded=false` وسبب التصنيف في `reason`.

## الإعدادات المهمة

- `GEMINI_API_KEY`: مطلوب لتوليد الإجابات، وليس لبناء الفهرس أو `/retrieve`.
- `GEMINI_MODEL`: موديل Gemini؛ الافتراضي `gemini-2.5-flash`.
- `ALLOW_MODEL_DOWNLOAD`: يسمح بتنزيل موديل Sentence Transformers عند غيابه.
- `CHROMA_DB_DIR`, `DATA_DIR`: مسار قاعدة البيانات ومصادر JSON.
- `API_KEY`: اختياري، لتفعيل حماية المسارات التشغيلية.
- `RATE_LIMIT_PER_MIN`: حد الطلبات لكل عنوان IP، والافتراضي 30؛ القيمة 0 تعطل الحد.
- `ALLOWED_ORIGINS`: قائمة نطاقات CORS مفصولة بفواصل، والافتراضي `*`.
- `AUTO_BUILD_INDEX`: بناء الفهرس تلقائيًا عند بدء الخادم إذا كان فارغًا.
- `HYBRID_SEARCH`: دمج نتائج BM25 والمتجهات، ويتطلب توفر موديل التضمين.

## التقييم وتحديث البيانات

```bash
python -m scripts.evaluate                 # تقييم الاسترجاع
python -m scripts.evaluate --hybrid        # مقارنة الاسترجاع الهجين
python -m scripts.calibrate                # اقتراح عتبة التشابه
python -m scripts.evaluate_answers --n 8   # استدعاء Gemini؛ يستهلك الحصة
pip install -r requirements-dev.txt
pytest
```

لتحديث بيانات القبول وإعادة بناء الفهرس، راجع [دليل تحديث البيانات](docs/UPDATING_DATA.md).

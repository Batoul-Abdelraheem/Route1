# SVU Faculty QA API

## التشغيل
pip install -r requirements.txt
uvicorn api:app --host 0.0.0.0 --port 8001
(أو شغّل run.bat على ويندوز / run.sh على لينكس وماك)

## الاستخدام
POST /ask   {"question": "..."}   ->   {"answer": "...", "found": true}
لو مفيش إجابة: {"answer": null, "found": false, "message": "..."}
GET /health  للتأكد إن الخدمة شغالة

curl -X POST http://localhost:8001/ask -H "Content-Type: application/json" -d '{"question": "كم عدد الكليات"}'

## لو التيم التاني هيكلمه من جهاز تاني
- على نفس الشبكة: استخدم IP جهازك بدل localhost، مثلا http://192.168.1.10:8001/ask
- من برّه الشبكة: بعد تشغيل الـ API شغّل  ngrok http 8001  وابعت الرابط اللي بيظهر + /ask

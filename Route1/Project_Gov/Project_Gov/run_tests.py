"""Runs the 30 questions in test_questions.json through gov_admin_structure and
compares status / answer text / first source url with the expected response."""
import json, sys
from function import gov_admin_structure

tests = json.load(open("test_questions.json", encoding="utf-8"))
ok = {"status": 0, "answer": 0, "source": 0}
for t in tests:
    req, exp = t["request"], t["expected_response"]
    got = gov_admin_structure(req["question"], req.get("faculty"))
    s = got["status"] == exp["status"]
    a = got["answer"].strip() == exp["answer"].strip()
    u = [x["url"] for x in got["sources"]] and exp["sources"] and exp["sources"][0]["url"] in [x["url"] for x in got["sources"]]
    u = bool(u) if exp["sources"] else not got["sources"]
    ok["status"] += s; ok["answer"] += a; ok["source"] += u
    if not (s and a and u) or "-v" in sys.argv:
        print(f"{t['id']} status={'OK' if s else 'XX'} answer={'OK' if a else 'XX'} source={'OK' if u else 'XX'}  Q: {req['question']}")
        if not a:
            print("   expected:", exp["answer"]); print("   got     :", got["answer"].replace("\n", " | "))
        if not u:
            print("   exp src:", [x["url"] for x in exp["sources"]]); print("   got src:", [x["url"] for x in got["sources"]])
n = len(tests)
print(f"\nstatus {ok['status']}/{n}   answer text {ok['answer']}/{n}   source {ok['source']}/{n}")

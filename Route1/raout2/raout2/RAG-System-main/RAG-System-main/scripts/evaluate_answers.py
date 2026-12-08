"""End-to-end check of final answers (calls Gemini -> uses quota).

Usage: python -m scripts.evaluate_answers --n 8
Checks: in-scope questions are grounded, out-of-scope ones fall back,
and the answer is written in the language of the question.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from rag.config import BASE_DIR, get_settings
from rag.pipeline import SVURagPipeline

AR = re.compile(r"[\u0600-\u06FF]")
LETTER = re.compile(r"[A-Za-z\u0600-\u06FF]")


def arabic_ratio(text: str) -> float:
    letters = LETTER.findall(text)
    return len(AR.findall(text)) / len(letters) if letters else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="eval_questions.json")
    ap.add_argument("--n", type=int, default=8, help="max questions (quota!)")
    args = ap.parse_args()

    pl = SVURagPipeline(settings=get_settings())
    if not pl.generator.is_api_key_configured():
        raise SystemExit("GEMINI_API_KEY is not configured in .env")

    question_file = Path(args.file)
    if not question_file.is_absolute():
        question_file = BASE_DIR / question_file
    questions = json.loads(question_file.read_text(encoding="utf-8"))
    inscope = [q for q in questions if not q.get("out_of_scope")]
    oos = [q for q in questions if q.get("out_of_scope")]
    half = max(args.n // 2, 1)
    sample = inscope[:half] + oos[: args.n - half]

    bad = 0
    for q in sample:
        f = q.get("filters") or {}
        res = pl.ask(q["question"], university_type=f.get("university_type"), student_type=f.get("student_type"))
        want_grounded = not q.get("out_of_scope")
        ratio = arabic_ratio(res["answer"])
        lang_ok = res["grounded"] is False or (ratio > 0.3 if res["language"] == "ar" else ratio < 0.15)
        ok = (res["grounded"] == want_grounded) and lang_ok
        bad += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] grounded={res['grounded']} lang={res['language']} | {q['question'][:60]}")
        if not ok:
            print("       answer:", res["answer"][:150].replace("\n", " "))
    print(f"\n{len(sample) - bad}/{len(sample)} passed")


if __name__ == "__main__":
    main()

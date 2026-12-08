"""Pick the best MIN_SIMILARITY_SCORE from eval_questions.json (vector mode only).

Usage:
  python -m scripts.calibrate            # report only
  python -m scripts.calibrate --apply    # also write the value into .env (backup: .env.bak)
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

from scripts.evaluate import is_relevant
from rag.config import BASE_DIR, get_settings
from rag.pipeline import SVURagPipeline


def set_env(path: Path, key: str, value: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    if path.exists():
        shutil.copy(path, path.with_name(".env.bak"))
    found = False
    for i, line in enumerate(lines):
        if re.match(rf"\s*{key}\s*=", line):
            lines[i] = f"{key}={value}"
            found = True
    if not found:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="eval_questions.json")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    pl = SVURagPipeline(settings=get_settings())
    if not pl.embedder.available:
        print("Embedding model not loaded (BM25 mode): similarity is synthetic. Calibration skipped.")
        return

    question_file = Path(args.file)
    if not question_file.is_absolute():
        question_file = BASE_DIR / question_file
    questions = json.loads(question_file.read_text(encoding="utf-8"))
    ins: list[tuple[float | None, str]] = []
    outs: list[tuple[float | None, str]] = []
    for q in questions:
        f = q.get("filters") or {}
        chunks = pl.retrieve(
            q["question"], top_k=6, min_similarity=0,
            university_type=f.get("university_type"), student_type=f.get("student_type"),
        )
        if q.get("out_of_scope"):
            outs.append((max((c.similarity for c in chunks), default=None), q["question"]))
        else:
            rel = [c.similarity for c in chunks if is_relevant(c, q.get("expect"))]
            ins.append((max(rel, default=None), q["question"]))

    print("\nIN-scope (similarity of best relevant chunk), lowest first:")
    for s, text in sorted(ins, key=lambda x: (x[0] is not None, x[0] or 0))[:8]:
        print(f"  {s if s is not None else '---':>7}  {text[:70]}")
    print("\nOUT-of-scope (top similarity), highest first:")
    for s, text in sorted(outs, key=lambda x: -(x[0] or -1))[:8]:
        print(f"  {s if s is not None else '---':>7}  {text[:70]}")

    scored = []
    for i in range(50, 96):
        t = i / 100
        ok_in = sum(1 for s, _ in ins if s is not None and s >= t)
        ok_out = sum(1 for s, _ in outs if s is None or s < t)
        scored.append((ok_in + ok_out, t, ok_in, ok_out))
    top = max(x[0] for x in scored)
    ties = [x for x in scored if x[0] == top]
    _, chosen, ok_in, ok_out = ties[len(ties) // 2]

    print(f"\nBest threshold: {chosen:.2f}  (in-scope kept {ok_in}/{len(ins)}, out-of-scope rejected {ok_out}/{len(outs)})")
    if ok_in < len(ins) or ok_out < len(outs):
        print("WARNING: no threshold separates the two groups perfectly - review the lists above.")
    if len(questions) < 40:
        print("NOTE: fewer than 40 questions; treat this value as provisional.")

    if args.apply:
        set_env(BASE_DIR / ".env", "MIN_SIMILARITY_SCORE", f"{chosen:.2f}")
        print(f"Wrote MIN_SIMILARITY_SCORE={chosen:.2f} to .env (backup .env.bak)")
    else:
        print("Run again with --apply to write it to .env")


if __name__ == "__main__":
    main()

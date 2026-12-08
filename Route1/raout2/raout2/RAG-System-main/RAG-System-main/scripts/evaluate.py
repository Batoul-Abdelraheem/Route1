"""Retrieval evaluation.

Usage:
  python -m scripts.evaluate --list-colleges
  python -m scripts.evaluate
  python -m scripts.evaluate --min-similarity 0      # ranking only, no threshold
  python -m scripts.evaluate --k 6 --verbose
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from rag.config import BASE_DIR, get_settings
from rag.pipeline import SVURagPipeline
from rag.stage5_retriever import STUDENT_FILTER_MAP, UNIV_FILTER_MAP, _normalize_arabic


def norm(s) -> str:
    return _normalize_arabic(str(s or ""))


def is_relevant(chunk, expect: dict) -> bool:
    """All given conditions must hold; inside each list, any item may match."""
    if not expect:
        return False
    meta = chunk.metadata or {}
    checks = []
    if expect.get("college_contains"):
        col = norm(meta.get("college", ""))
        checks.append(any(norm(x) in col for x in expect["college_contains"]))
    if expect.get("text_contains"):
        txt = norm(chunk.text)
        checks.append(any(norm(x) in txt for x in expect["text_contains"]))
    if expect.get("university_type"):
        allowed = UNIV_FILTER_MAP.get(expect["university_type"], [expect["university_type"]])
        checks.append(norm(meta.get("university_type", "")) in {norm(x) for x in allowed})
    if expect.get("student_type"):
        allowed = STUDENT_FILTER_MAP.get(expect["student_type"], [expect["student_type"]])
        checks.append(norm(meta.get("student_type", "")) in {norm(x) for x in allowed})
    return bool(checks) and all(checks)


def list_colleges(pipeline) -> None:
    data = pipeline.indexer.get_collection().get(include=["metadatas"])
    metas = data.get("metadatas") or []
    print(f"Total chunks: {len(metas)}\n")
    for field in ("university_type", "student_type", "language", "college", "source_file"):
        counter = Counter(str((m or {}).get(field, "")) for m in metas)
        print(f"== {field} ({len(counter)} values) ==")
        for value, count in counter.most_common():
            print(f"  {count:4d}  {value}")
        print()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="eval_questions.json")
    parser.add_argument("--k", type=int, default=6)
    parser.add_argument("--min-similarity", type=float, default=None)
    parser.add_argument("--list-colleges", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--hybrid", action="store_true", help="fuse vector + BM25 (vector mode only)")
    args = parser.parse_args()

    pipeline = SVURagPipeline(settings=get_settings())
    if args.hybrid:
        pipeline.retriever.hybrid = True
    print(f"Retrieval mode: {'vector' if pipeline.embedder.available else 'BM25 (model-free)'}")

    if args.list_colleges:
        list_colleges(pipeline)
        return

    question_file = Path(args.file)
    if not question_file.is_absolute():
        question_file = BASE_DIR / question_file
    questions = json.loads(question_file.read_text(encoding="utf-8"))
    ranks: list[int | None] = []
    oos_total = oos_ok = 0
    failures = []

    for q in questions:
        filters = q.get("filters") or {}
        chunks = pipeline.retrieve(
            query=q["question"],
            top_k=args.k,
            min_similarity=args.min_similarity,
            university_type=filters.get("university_type"),
            student_type=filters.get("student_type"),
        )

        if q.get("out_of_scope"):
            oos_total += 1
            if not chunks:
                oos_ok += 1
            else:
                failures.append((q, chunks, "should have returned nothing"))
            continue

        rank = next((i for i, c in enumerate(chunks, 1) if is_relevant(c, q.get("expect"))), None)
        ranks.append(rank)
        if rank is None:
            failures.append((q, chunks, "no relevant chunk"))
        elif args.verbose:
            print(f"[rank {rank}] {q['question']}")

    n = len(ranks)
    print(f"\nIn-scope questions: {n} | Out-of-scope: {oos_total}")
    if n:
        for k in (1, 3, args.k):
            hits = sum(1 for r in ranks if r is not None and r <= k)
            print(f"  Hit@{k}: {hits}/{n} = {hits / n:.1%}")
        mrr = sum(1 / r for r in ranks if r) / n
        print(f"  MRR: {mrr:.3f}")
    if oos_total:
        print(f"  Correctly rejected out-of-scope: {oos_ok}/{oos_total}")

    if failures:
        print(f"\n--- Failures ({len(failures)}) ---")
        for q, chunks, reason in failures:
            print(f"\nQ: {q['question']}\n   reason: {reason}")
            for c in chunks[:3]:
                m = c.metadata or {}
                print(f"   -> {c.similarity:.3f} | {m.get('college','')} | {m.get('university_type','')} | {m.get('student_type','')}")
            if not chunks:
                print("   -> (no chunks returned)")


if __name__ == "__main__":
    main()

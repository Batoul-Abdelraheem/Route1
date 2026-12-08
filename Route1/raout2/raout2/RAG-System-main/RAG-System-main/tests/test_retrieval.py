import json
from pathlib import Path

import pytest

from scripts.evaluate import is_relevant
from rag.config import get_settings
from rag.pipeline import SVURagPipeline


@pytest.fixture(scope="module")
def pipeline():
    return SVURagPipeline(settings=get_settings())


@pytest.fixture(scope="module")
def questions():
    path = Path(__file__).resolve().parents[1] / "eval_questions.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _filters(q):
    f = q.get("filters") or {}
    return {"university_type": f.get("university_type"), "student_type": f.get("student_type")}


def test_hit_at_6(pipeline, questions):
    inscope = [q for q in questions if not q.get("out_of_scope")]
    hits = sum(
        1 for q in inscope
        if any(is_relevant(c, q["expect"]) for c in pipeline.retrieve(q["question"], top_k=6, **_filters(q)))
    )
    assert hits / len(inscope) >= 0.85


def test_out_of_scope_rejected(pipeline, questions):
    oos = [q for q in questions if q.get("out_of_scope")]
    rejected = sum(1 for q in oos if not pipeline.retrieve(q["question"], top_k=6, **_filters(q)))
    assert rejected / len(oos) >= 0.8

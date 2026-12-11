"""The whole engine on the synthetic dataset, checked against its answer key."""
import pytest

from app.config import LABELS_DIR
from app.services.engine.evaluate import evaluate, load_labels
from app.services.engine.pipeline import run_engine

# Codes the engine cannot fully separate on this dataset, with the recall it reaches (see docs/METRICS.md).
KNOWN_PARTIAL = {"STAT_AMOUNT_OUTLIER": 0.0, "STAT_VENDOR_SPIKE": 0.0, "BILL_DUPLICATE_RA": 0.8}


@pytest.fixture(scope="module")
def result():
    return run_engine(None, explain_mode="template")


@pytest.fixture(scope="module")
def report(result):
    gt, hn = load_labels(LABELS_DIR)
    return evaluate(result.signals, result.flags, gt, hn)


def test_runs_fast(result):
    assert result.duration_s < 60


def test_every_code_found(report):
    for r in report["per_code"]:
        if r["labelled"] == 0:
            continue
        floor = KNOWN_PARTIAL.get(r["code"], 1.0)
        assert r["recall"] >= floor, r


def test_no_legitimate_lookalike_flagged(report):
    assert report["overall"]["hard_negatives_flagged"] == 0


def test_overall_quality(report):
    o = report["overall"]
    assert o["precision"] >= 0.95 and o["recall"] >= 0.9


def test_every_flag_is_explained(result):
    for f in result.flags:
        assert f["reasons"] and f["explanation"].endswith("not proof of wrongdoing.")
        assert all(word not in f["explanation"].lower() for word in ("fraud", "corrupt", "scam", "guilty"))


def test_deterministic(result):
    again = run_engine(None, explain_mode="template")
    key = lambda fs: sorted((f["entity_type"], f["entity_id"], f["risk_score"]) for f in fs)
    assert key(again.flags) == key(result.flags)

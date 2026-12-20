"""The read-only evaluation script runs, is internally consistent and does not modify its inputs.

Run from the backend/ folder:   python -m pytest -v tests/test_evaluate_analysis.py
"""
import hashlib

import pytest

from pipeline import config

needs_files = pytest.mark.skipif(not (config.TEST_PREDICTIONS_CSV.exists() and config.RAW_CSV.exists()
                                      and config.MODEL_JOBLIB.exists()), reason="artifacts or raw data missing")


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@needs_files
def test_evaluation_is_consistent_and_read_only():
    from scripts.evaluate_analysis import evaluate
    before = {p: _sha(p) for p in (config.TEST_PREDICTIONS_CSV, config.RAW_CSV, config.MODEL_JOBLIB)}
    r = evaluate()
    assert {p: _sha(p) for p in before} == before                       # inputs untouched
    bands = r["risk_bands"]["bands"]
    assert r["risk_bands"]["label_and_risk_consistent"] is True
    assert sum(b["postings"] for b in bands.values()) == r["test_postings"] == 3519
    assert sum(b["fraudulent"] for b in bands.values()) == r["test_fraudulent"] == 171
    assert bands["high"]["fraudulent"] == 96 and bands["high"]["genuine"] == 15      # = TP and FP of Section 8
    assert r["threshold"] == pytest.approx(0.4712, abs=1e-4)

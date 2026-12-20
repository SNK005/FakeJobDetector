"""Model service: loads the saved Phase 3 bundle ONCE (FastAPI lifespan) and serves predictions.

A request goes through exactly the code used to build the training data:
    raw posting -> pipeline.clean.clean_dataframe (Stage 2) -> fitted preprocessor (Stage 3,
    inside the saved sklearn Pipeline) -> calibrated linear SVM (Stage 4) -> threshold from CV.
Nothing is refitted here. Values outside the training IQR bounds are NOT clipped or rejected
(approved decision); the outlier filter only ever applied to training rows.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from pipeline import config
from pipeline.clean import clean_dataframe
from pipeline.features import feature_inputs

from app import explain as explain_mod
from app.db import utcnow
from app.errors import ModelNotReadyError

log = logging.getLogger("app.model")

REQUIRED_KEYS = {"pipeline", "threshold", "model_version", "model_name", "input_columns"}


class ModelService:
    def __init__(self, model_path: Path):
        self.model_path = Path(model_path)
        self.bundle: dict | None = None
        self.loaded_at: datetime | None = None
        self.error: str | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ loading
    def load(self) -> None:
        """Load (or reload) the bundle. On failure the previous bundle stays active."""
        with self._lock:
            try:
                bundle = joblib.load(self.model_path)
                missing = REQUIRED_KEYS - set(bundle)
                if missing:
                    raise ValueError(f"model bundle is missing keys: {sorted(missing)}")
                if list(bundle["input_columns"]) != list(config.FEATURE_INPUT_COLS):
                    raise ValueError("model bundle input columns do not match the current pipeline")
            except Exception as exc:
                self.error = f"{type(exc).__name__}: {exc}"
                log.error("Could not load the model from %s: %s", self.model_path, self.error)
                raise
            self.bundle, self.loaded_at, self.error = bundle, utcnow(), None
            log.info("Loaded model %s (threshold %.4f) from %s", bundle["model_version"], bundle["threshold"],
                     self.model_path)

    @property
    def ready(self) -> bool:
        return self.bundle is not None

    def _require(self) -> dict:
        if self.bundle is None:
            raise ModelNotReadyError("The model is not loaded. An administrator must reload it.")
        return self.bundle

    def info(self) -> dict:
        b = self.bundle
        if b is None:
            return {"loaded": False, "error": self.error}
        return {"loaded": True, "model_name": b["model_name"], "model_version": b["model_version"],
                "model_description": b.get("model_description"), "threshold": float(b["threshold"]),
                "n_features": b.get("n_features"), "trained_rows": len(b.get("fit_job_ids", [])) or None,
                "created_at": b.get("created_at"), "loaded_at": self.loaded_at, "error": self.error}

    # ------------------------------------------------------------------ inference
    @staticmethod
    def clean_posting(posting: dict) -> pd.DataFrame:
        """One raw posting -> one cleaned row, using the approved Stage 2 code unchanged.
        job_id and fraudulent are placeholders required by clean_dataframe's input format; neither
        is a model feature (FEATURE_INPUT_COLS excludes both)."""
        row = {col: None for col in config.EXPECTED_COLUMNS}
        for col in config.EXPECTED_COLUMNS:
            if col in posting and posting[col] is not None:
                row[col] = posting[col]
        for col in config.BINARY_COLS:
            row[col] = int(bool(posting.get(col, False)))
        row[config.ID_COL], row[config.TARGET] = 1, 0
        raw = pd.DataFrame([row], columns=config.EXPECTED_COLUMNS).astype({c: object for c in config.EXPECTED_COLUMNS
                                                                          if c not in (config.ID_COL, config.TARGET, *config.BINARY_COLS)})
        cleaned, _, _ = clean_dataframe(raw)
        return cleaned

    def predict(self, posting: dict) -> dict:
        bundle = self._require()
        cleaned = self.clean_posting(posting)
        p = float(bundle["pipeline"].predict_proba(feature_inputs(cleaned))[:, 1][0])
        threshold = float(bundle["threshold"])
        is_fraud = p >= threshold
        return {"label": "fraudulent" if is_fraud else "genuine", "is_fraudulent": bool(is_fraud),
                "fraud_probability": round(p, 6), "confidence": round(p if is_fraud else 1 - p, 6),
                "threshold": threshold, "model_version": bundle["model_version"]}

    def explain(self, posting: dict, top_n: int = explain_mod.DEFAULT_TOP_N) -> dict:
        """Exact model-score contributions behind predict() for the same posting (see app/explain.py).
        Read-only: uses the same cleaning and the same saved pipeline; predict() is not involved."""
        bundle = self._require()
        cleaned = self.clean_posting(posting)
        return explain_mod.explain(bundle["pipeline"], feature_inputs(cleaned), model_dump_row(cleaned), top_n)

    def features(self, posting: dict, top_n: int = 15) -> dict:
        """Stage 3 view of one posting: how many features are active, per block, and the strongest
        TF-IDF terms. Read-only; nothing is fitted."""
        bundle = self._require()
        cleaned = self.clean_posting(posting)
        pre = bundle["pipeline"].named_steps["preprocess"]
        X = pre.transform(feature_inputs(cleaned)).tocsr()
        names = pre.get_feature_names_out()
        active = X.indices
        blocks: dict[str, int] = {}
        for i in active:
            b = names[i].split("__", 1)[0]
            blocks[b] = blocks.get(b, 0) + 1
        text_idx = [i for i in active if names[i].startswith(("text__", "title__"))]
        weights = {names[i]: float(X[0, i]) for i in text_idx}
        top = sorted(weights.items(), key=lambda kv: -kv[1])[:top_n]
        bounds = bundle.get("outliers", {}).get("bounds", {})
        salary = {}
        for col, b in bounds.items():
            v = cleaned[col].iloc[0]
            value = None if pd.isna(v) else float(v)
            outside = value is not None and b.get("lower") is not None and not (b["lower"] <= value <= b["upper"])
            salary[col] = {"value": value, "training_bounds": [b.get("lower"), b.get("upper")],
                           "outside_training_bounds": bool(outside)}
        return {"n_features_total": int(len(names)), "n_active_features": int(len(active)),
                "active_by_block": blocks,
                "top_text_terms": [{"feature": n, "tfidf": round(w, 4)} for n, w in top],
                "salary_features": salary,
                "note": "Values outside the training bounds are kept unchanged (outlier removal applies to training rows only)."}


def model_dump_row(cleaned: pd.DataFrame) -> dict:
    """JSON-friendly version of one cleaned row (NaN -> None, numpy -> Python)."""
    row = cleaned.iloc[0].to_dict()
    out = {}
    for k, v in row.items():
        if isinstance(v, (np.integer,)):
            v = int(v)
        elif isinstance(v, (np.floating, float)):
            v = None if np.isnan(v) else float(v)
        out[k] = v
    return out

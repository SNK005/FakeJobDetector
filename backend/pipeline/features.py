"""Stage 3: feature engineering and preprocessing (Step 2.5). NO model is trained here.

What happens, in order:
1. Load clean.csv and splits.csv. Training rows = split_primary "train" (CV folds 0, 1, 2, 4);
   test rows = split_primary "test" (CV fold 3, the held-out test set).
2. Outliers (requirement B2), strategy "remove_train":
   - IQR bounds Q1 - k*IQR and Q3 + k*IQR (k = 3.0) on log10_salary_mid and log10_range_ratio,
     learned from TRAINING rows only; rows without a salary (NaN) are never flagged;
   - flagged rows are removed from the TRAINING set only, in memory. No file loses rows;
     an audit list of removed rows is written to data/interim/;
   - test rows (and later live inputs) are never removed and never changed.
3. Preprocessing (requirement B3: at least 3 transformations, fitted on training data only):
     text   TF-IDF on text_combined (words + word pairs)        learns vocabulary + IDF
     title  TF-IDF on title_clean                               learns vocabulary + IDF
     cat    one-hot encoding with rare-category grouping        learns categories + rare ones
     salary median imputation -> standard scaling               learns medians, mean, std
     counts median imputation -> log1p -> standard scaling      learns medians, mean, std
     flags  0/1 indicators passed through unchanged
   The preprocessor is fitted WITHOUT the label (fit(X), no y) and only on training rows left
   after outlier removal. It then transforms the training and the test rows.
4. Save the fitted preprocessor + IQR bounds + metadata with joblib (artifacts/preprocessor.joblib)
   and a JSON report (artifacts/features_report.json).

Phase 3 reuses build_preprocessor() (unfitted) and the outlier functions INSIDE each training-only
CV fold, so validation rows never influence their own preprocessing. Phase 4 loads the saved bundle
once at API startup.

Run from the backend/ folder (after split):   python -m pipeline.features
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from pipeline import config
from pipeline.clean import load_clean

log = config.get_logger("features")

# columns that must never become features (checked by validate_feature_names)
FORBIDDEN_FEATURE_COLS = [config.ID_COL, config.TARGET, "dup_group_id", "company_group_id", "split_group_id",
                          "split_primary", "company_fold", "salary_min_raw", "salary_max_raw"]
BLOCKS = ["text", "title", "cat", "salary", "counts", "flags"]


# ----------------------------------------------------------------------------- data
def load_train_test(clean_csv: Path = config.CLEAN_CSV,
                    splits_csv: Path = config.SPLITS_CSV) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join clean.csv with splits.csv and return (train, test), each sorted by job_id."""
    clean = load_clean(clean_csv)
    splits = pd.read_csv(splits_csv)
    if set(clean[config.ID_COL]) != set(splits[config.ID_COL]) or not splits[config.ID_COL].is_unique:
        raise ValueError("clean.csv and splits.csv do not contain the same job_ids exactly once.")
    df = clean.merge(splits[[config.ID_COL, "split_primary", "company_fold"]], on=config.ID_COL,
                     how="inner", validate="one_to_one")
    if not ((df.split_primary == "test") == (df.company_fold == config.PRIMARY_TEST_FOLD)).all():
        raise ValueError(f"The test set must be exactly CV fold {config.PRIMARY_TEST_FOLD}.")
    train = df[df.split_primary == "train"].sort_values(config.ID_COL).reset_index(drop=True)
    test = df[df.split_primary == "test"].sort_values(config.ID_COL).reset_index(drop=True)
    return train, test


def check_no_test_rows(fit_rows: pd.DataFrame, test: pd.DataFrame) -> None:
    """Hard leakage check: no row used for fitting may be a test row."""
    overlap = set(fit_rows[config.ID_COL]) & set(test[config.ID_COL])
    if overlap:
        raise ValueError(f"Leakage: {len(overlap)} test rows are in the fitting data. Stopping.")


# ----------------------------------------------------------------------------- outliers (IQR)
def fit_iqr_bounds(train: pd.DataFrame, cols: list[str] = config.OUTLIER_COLS,
                   k: float = config.IQR_K) -> dict:
    """IQR bounds per column, from the given (training) rows only. NaN values are ignored.
    A column without any value gets lower = upper = None (nothing is ever flagged)."""
    bounds = {}
    for col in cols:
        x = train[col].dropna()
        if x.empty:
            bounds[col] = {"q1": None, "q3": None, "iqr": None, "lower": None, "upper": None, "n_values": 0}
            continue
        q1, q3 = float(x.quantile(0.25)), float(x.quantile(0.75))
        iqr = q3 - q1
        bounds[col] = {"q1": q1, "q3": q3, "iqr": iqr, "lower": q1 - k * iqr, "upper": q3 + k * iqr,
                       "n_values": int(x.size)}
    return bounds


def flag_outliers(df: pd.DataFrame, bounds: dict) -> pd.DataFrame:
    """One True/False column per bounded column plus 'any'. Values exactly on a bound are kept;
    NaN is never an outlier."""
    flags = pd.DataFrame(index=df.index)
    for col, b in bounds.items():
        if b["lower"] is None:
            flags[col] = False
        else:
            flags[col] = df[col].notna() & ((df[col] < b["lower"]) | (df[col] > b["upper"]))
    flags["any"] = flags.any(axis=1) if len(bounds) else False
    return flags


def remove_train_outliers(train: pd.DataFrame, bounds: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Remove flagged rows from the TRAINING data. Returns (kept rows, audit table, summary)."""
    flags = flag_outliers(train, bounds)
    removed = train.loc[flags["any"]]
    audit = pd.DataFrame({config.ID_COL: removed[config.ID_COL], config.TARGET: removed[config.TARGET]})
    for col, b in bounds.items():
        audit[col] = removed[col]
        audit[f"outlier_{col}"] = flags.loc[flags["any"], col]
        audit[f"{col}_side"] = np.select([removed[col] < (b["lower"] if b["lower"] is not None else -np.inf),
                                          removed[col] > (b["upper"] if b["upper"] is not None else np.inf)],
                                         ["below", "above"], "")
    y = train[config.TARGET]
    summary = {
        "rows_before": int(len(train)), "rows_removed": int(flags["any"].sum()),
        "rows_after": int(len(train) - flags["any"].sum()),
        "genuine_removed": int(((y == 0) & flags["any"]).sum()),
        "fraud_removed": int(((y == 1) & flags["any"]).sum()),
        "fraud_before": int(y.sum()), "fraud_after": int(y[~flags["any"]].sum()),
        "per_column": {col: {"flagged": int(flags[col].sum()),
                             "below": int((train[col] < b["lower"]).sum()) if b["lower"] is not None else 0,
                             "above": int((train[col] > b["upper"]).sum()) if b["upper"] is not None else 0,
                             "fraud_flagged": int((flags[col] & (y == 1)).sum())}
                       for col, b in bounds.items()},
    }
    return train.loc[~flags["any"]].reset_index(drop=True), audit.reset_index(drop=True), summary


# ----------------------------------------------------------------------------- preprocessor
def build_preprocessor() -> ColumnTransformer:
    """Return the UNFITTED preprocessor. Output: one sparse matrix (rows x features)."""
    onehot = OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=config.MIN_CATEGORY_FREQ,
                           sparse_output=True)
    salary = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    counts = Pipeline([("impute", SimpleImputer(strategy="median")),
                       ("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                       ("scale", StandardScaler())])
    return ColumnTransformer(
        [("text", TfidfVectorizer(**config.TFIDF_TEXT_PARAMS), config.TEXT_FEATURE),     # a single column name:
         ("title", TfidfVectorizer(**config.TFIDF_TITLE_PARAMS), config.TITLE_FEATURE),  # the vectoriser gets 1-D text
         ("cat", onehot, config.CAT_FEATURES),
         ("salary", salary, config.SALARY_NUM_FEATURES),
         ("counts", counts, config.COUNT_NUM_FEATURES),
         ("flags", "passthrough", config.FLAG_FEATURES)],
        remainder="drop", sparse_threshold=1.0)                  # always return a sparse matrix


def feature_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Select the model input columns (never the label, ids or raw salary amounts)."""
    missing = [c for c in config.FEATURE_INPUT_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Input is missing feature columns: {missing}")
    return df[config.FEATURE_INPUT_COLS]


def fit_preprocessor(train_rows: pd.DataFrame) -> ColumnTransformer:
    """Fit a new preprocessor on the given TRAINING rows. The label is not passed (fit(X) only)."""
    return build_preprocessor().fit(feature_inputs(train_rows))


def block_sizes(preprocessor: ColumnTransformer) -> dict:
    names = preprocessor.get_feature_names_out()
    prefixes = pd.Series([n.split("__", 1)[0] for n in names])
    return {b: int((prefixes == b).sum()) for b in BLOCKS}


def validate_feature_names(preprocessor: ColumnTransformer) -> None:
    names = list(preprocessor.get_feature_names_out())
    if len(names) != len(set(names)):
        raise ValueError("Feature names are not unique.")
    structured = [n.split("__", 1)[1] for n in names if n.split("__", 1)[0] in {"salary", "counts", "flags"}]
    bad = [c for c in FORBIDDEN_FEATURE_COLS if c in structured]
    if bad:
        raise ValueError(f"Forbidden columns used as features: {bad}")


def check_matrix(X, name: str) -> None:
    if not np.isfinite(X.data).all():
        raise ValueError(f"{name} contains NaN or infinite values.")


# ----------------------------------------------------------------------------- save / load
def ids_fingerprint(ids) -> str:
    return hashlib.sha256(",".join(map(str, sorted(ids))).encode()).hexdigest()


def save_bundle(path: Path, preprocessor: ColumnTransformer, bounds: dict, fit_rows: pd.DataFrame) -> dict:
    bundle = {
        "preprocessor": preprocessor,
        "input_columns": list(config.FEATURE_INPUT_COLS),
        "feature_names": list(preprocessor.get_feature_names_out()),
        "n_features": int(len(preprocessor.get_feature_names_out())),
        "block_sizes": block_sizes(preprocessor),
        "outlier": {"strategy": config.OUTLIER_STRATEGY, "method": config.OUTLIER_METHOD,
                    "k": config.IQR_K, "columns": list(config.OUTLIER_COLS), "bounds": bounds,
                    "applies_to": "training rows only; test and live inputs are never removed or changed"},
        "fit_rows": int(len(fit_rows)),
        "fit_job_ids_sha256": ids_fingerprint(fit_rows[config.ID_COL]),
        "sklearn_version": sklearn.__version__, "joblib_version": joblib.__version__,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    return bundle


def load_bundle(path: Path = config.PREPROCESSOR_JOBLIB) -> dict:
    bundle = joblib.load(path)
    if bundle.get("sklearn_version") != sklearn.__version__:
        log.warning("Preprocessor saved with scikit-learn %s, running %s.", bundle.get("sklearn_version"),
                    sklearn.__version__)
    return bundle


def transform(bundle: dict, df: pd.DataFrame):
    """Transform rows (test rows or live inputs) with a saved bundle. Values are NOT clipped or removed."""
    return bundle["preprocessor"].transform(feature_inputs(df))


# ----------------------------------------------------------------------------- entry point
def run_features(clean_csv: Path = config.CLEAN_CSV, splits_csv: Path = config.SPLITS_CSV,
                 preprocessor_path: Path = config.PREPROCESSOR_JOBLIB,
                 report_path: Path = config.FEATURES_REPORT_JSON,
                 removed_csv: Path = config.REMOVED_OUTLIERS_CSV) -> dict:
    log.info("=== Stage 3: feature engineering (preprocessing only, no model) ===")
    if config.OUTLIER_STRATEGY != "remove_train":
        raise ValueError(f"Unsupported OUTLIER_STRATEGY {config.OUTLIER_STRATEGY!r}; only 'remove_train' is approved.")
    train, test = load_train_test(clean_csv, splits_csv)
    test_before = test.copy()
    log.info("Training rows: %s (%s fraud) | test rows (fold %d): %s (%s fraud)",
             f"{len(train):,}", int(train[config.TARGET].sum()), config.PRIMARY_TEST_FOLD,
             f"{len(test):,}", int(test[config.TARGET].sum()))
    check_no_test_rows(train, test)

    # -- outliers: bounds from training rows only, removal from training rows only
    bounds = fit_iqr_bounds(train)
    train_fit, audit, out = remove_train_outliers(train, bounds)
    for col, b in bounds.items():
        pc = out["per_column"][col]
        log.info("IQR (k=%.1f) %s: Q1 %.4f, Q3 %.4f, IQR %.4f -> bounds [%.4f, %.4f] from %s training values; "
                 "flagged %d (below %d, above %d; fraud %d)", config.IQR_K, col, b["q1"], b["q3"], b["iqr"],
                 b["lower"], b["upper"], f"{b['n_values']:,}", pc["flagged"], pc["below"], pc["above"], pc["fraud_flagged"])
    log.info("Outlier removal (training only): %s -> %s rows; removed %d (%d genuine, %d fraud); "
             "training fraud %d -> %d", f"{out['rows_before']:,}", f"{out['rows_after']:,}", out["rows_removed"],
             out["genuine_removed"], out["fraud_removed"], out["fraud_before"], out["fraud_after"])
    test_flags = flag_outliers(test, bounds)
    log.info("Test rows outside the training bounds: %d (kept unchanged, as approved)", int(test_flags["any"].sum()))

    # -- fit the preprocessor on the remaining training rows only (no label)
    check_no_test_rows(train_fit, test)
    preprocessor = fit_preprocessor(train_fit)
    validate_feature_names(preprocessor)
    X_train = preprocessor.transform(feature_inputs(train_fit))
    X_test = preprocessor.transform(feature_inputs(test))
    check_matrix(X_train, "X_train")
    check_matrix(X_test, "X_test")
    pd.testing.assert_frame_equal(test, test_before)                  # test rows were not changed
    blocks = block_sizes(preprocessor)
    log.info("Features: %s in total | %s", f"{X_train.shape[1]:,}", " | ".join(f"{b} {n:,}" for b, n in blocks.items()))
    log.info("X_train %s (density %.4f%%) | X_test %s (density %.4f%%)", X_train.shape,
             X_train.nnz / np.prod(X_train.shape) * 100, X_test.shape, X_test.nnz / np.prod(X_test.shape) * 100)

    # -- save
    bundle = save_bundle(preprocessor_path, preprocessor, bounds, train_fit)
    removed_csv.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(removed_csv, index=False)
    report = {
        "created_at": bundle["created_at"],
        "split": {"train_rows_before_outliers": out["rows_before"], "train_rows_fitted": out["rows_after"],
                  "train_fraud_fitted": out["fraud_after"], "test_rows": int(len(test)),
                  "test_fraud": int(test[config.TARGET].sum()), "test_fold": config.PRIMARY_TEST_FOLD},
        "outliers": {"strategy": config.OUTLIER_STRATEGY, "method": config.OUTLIER_METHOD, "k": config.IQR_K,
                     "bounds": bounds, **out, "test_rows_outside_bounds_kept": int(test_flags["any"].sum())},
        "features": {"n_features": int(X_train.shape[1]), "blocks": blocks,
                     "text_vocabulary": len(preprocessor.named_transformers_["text"].vocabulary_),
                     "title_vocabulary": len(preprocessor.named_transformers_["title"].vocabulary_)},
        "matrices": {"X_train_shape": list(X_train.shape), "X_test_shape": list(X_test.shape),
                     "X_train_nnz": int(X_train.nnz), "X_test_nnz": int(X_test.nnz)},
        "transformations_fitted_on_training_only": ["TF-IDF (text_combined)", "TF-IDF (title_clean)",
                                                    "one-hot encoding with rare-category grouping",
                                                    "median imputation", "log1p", "standard scaling",
                                                    "IQR outlier bounds (row filter)"],
        "fit_job_ids_sha256": bundle["fit_job_ids_sha256"],
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log.info("Leakage checks passed: no test row used for any fitting; test rows unchanged; label not used.")
    log.info("Wrote %s, %s and %s", preprocessor_path, report_path, removed_csv)
    return {"report": report, "bundle": bundle, "X_train": X_train, "X_test": X_test,
            "train_fit": train_fit, "test": test, "audit": audit}


if __name__ == "__main__":
    run_features()

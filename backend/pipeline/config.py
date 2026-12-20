"""Shared settings for the pipeline: file paths, random seed, column lists and logging.

Keeping these in one place means every stage reads the same paths and constants,
so a change (for example the random seed) only has to be made once.
"""
from __future__ import annotations

import logging
from pathlib import Path

# ----------------------------------------------------------------------------- paths
BACKEND_DIR = Path(__file__).resolve().parents[1]          # .../FakeJobDetection/backend
DATA_DIR = BACKEND_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"                          # git-ignored, rebuilt by the pipeline
PROCESSED_DIR = DATA_DIR / "processed"                      # only splits.csv is committed
LOG_DIR = BACKEND_DIR / "logs"                              # git-ignored

RAW_CSV = RAW_DIR / "fake_job_postings.csv"                 # original Kaggle file: READ ONLY
MANIFEST_JSON = RAW_DIR / "manifest.json"
VALIDATED_CSV = INTERIM_DIR / "validated.csv"
REJECTED_CSV = INTERIM_DIR / "rejected.csv"
CLEAN_CSV = PROCESSED_DIR / "clean.csv"                     # git-ignored, rebuilt by clean.py
REMOVED_DUPLICATES_CSV = INTERIM_DIR / "removed_exact_duplicates.csv"   # audit trail of removed copies
SPLITS_CSV = PROCESSED_DIR / "splits.csv"                   # COMMITTED: ids, group ids and split assignments only
REMOVED_OUTLIERS_CSV = INTERIM_DIR / "removed_outliers_train.csv"      # audit trail of removed TRAINING rows
ARTIFACTS_DIR = BACKEND_DIR / "artifacts"                   # git-ignored, rebuilt by features.py
PREPROCESSOR_JOBLIB = ARTIFACTS_DIR / "preprocessor.joblib" # fitted preprocessor bundle (reused in Phases 3-4)
FEATURES_REPORT_JSON = ARTIFACTS_DIR / "features_report.json"
MODEL_JOBLIB = ARTIFACTS_DIR / "model.joblib"               # final fitted preprocessor + classifier (Phase 3)
CV_RESULTS_JSON = ARTIFACTS_DIR / "cv_results.json"         # model comparison on training folds 0, 1, 2, 4
METRICS_JSON = ARTIFACTS_DIR / "metrics.json"               # ONE evaluation on the held-out fold 3
TEST_PREDICTIONS_CSV = ARTIFACTS_DIR / "test_predictions.csv"

# ----------------------------------------------------------------------------- dataset facts
DATASET_NAME = "Real or Fake? Fake Job Posting Prediction"
DATASET_SOURCE_URL = "https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction"

RANDOM_SEED = 42

ID_COL = "job_id"
TARGET = "fraudulent"
TEXT_COLS = ["title", "company_profile", "description", "requirements", "benefits"]
CATEGORICAL_COLS = ["location", "department", "salary_range", "employment_type",
                    "required_experience", "required_education", "industry", "function"]
BINARY_COLS = ["telecommuting", "has_company_logo", "has_questions"]

# The exact 18 columns (and order) of the original CSV.
EXPECTED_COLUMNS = [
    "job_id", "title", "location", "department", "salary_range", "company_profile",
    "description", "requirements", "benefits", "telecommuting", "has_company_logo",
    "has_questions", "employment_type", "required_experience", "required_education",
    "industry", "function", "fraudulent",
]

# ----------------------------------------------------------------------------- cleaning (Step 2.3)
# A text value counts as MISSING when, after Unicode normalisation and trimming, it is empty
# (this covers whitespace-only and non-breaking-space-only values) or equals one of these
# tokens (case-insensitive). Meaningful labels such as "Unspecified", "Not Applicable" and
# "Other" are NOT in this list and are kept as real categories.
MISSING_TOKENS = {"n/a", "na", "none", "null", "nan"}
UNKNOWN = "Unknown"                                         # fill value for missing categorical fields

# Short categorical fields that are kept as categories (missing -> "Unknown").
CLEAN_CATEGORICAL_COLS = ["employment_type", "required_experience", "required_education",
                          "industry", "function", "department"]
# Columns that get an is_missing_<column> indicator (0/1), computed AFTER hidden-missing detection.
MISSING_FLAG_COLS = ["location", "department", "salary_range", "company_profile", "requirements",
                     "benefits", "employment_type", "required_experience", "required_education",
                     "industry", "function"]
# Long text fields merged into one document for TF-IDF (title stays separate).
COMBINED_TEXT_COLS = ["company_profile", "description", "requirements", "benefits"]

# ----------------------------------------------------------------------------- splitting (Step 2.4)
# Requirement B5: "held-out test set (train/test split of at least 80/20, or cross-validation)".
# Approved design (2026-12-05): 5-fold group-aware cross-validation (StratifiedGroupKFold), with
# fold 3 used as the primary held-out test set.
#
# The one-row arithmetic limitation: the cleaned data has 17,599 rows and 17,599 is not divisible
# by 5. Training >= 80% needs train >= 14,079.2, i.e. test <= 3,519 rows; test >= 20% needs
# test >= 3,519.8, i.e. test >= 3,520 rows. No whole number satisfies both, for ANY split method.
# Training >= 80% is therefore checked strictly, and the test share may fall short of 20% by
# less than one row (fold 3 = 3,519 rows = 19.9955%; 80.00% / 20.00% when rounded).
PRIMARY_N_SPLITS = 5
PRIMARY_TEST_FOLD = 3
MIN_TRAIN_FRACTION = 0.80                 # hard check: training must hold AT LEAST 80% of rows
MIN_TEST_FRACTION = 0.20                  # hard check: test >= 20%, minus less than one row (see above)
FRAUD_RATIO_WARN_PTS = 1.5                # warn if train/test fraud rates differ by more than this
# Cross-validation folds (stored as company_fold): the same 5 group folds, used for the 5-fold
# group CV and the company-generalisation evaluation. With equal settings, the primary test set is
# exactly company_fold == PRIMARY_TEST_FOLD (checked in split.validate_splits).
COMPANY_N_SPLITS = 5

# ----------------------------------------------------------------------------- salary (used from Step 2.3)
# Every salary_range value is given exactly one status. Keeping a status for each case lets the
# model tell "no salary was given" apart from "a salary was given but is unusable".
SALARY_STATUSES = {
    "missing":       "No salary given (NaN, empty or whitespace-only).",
    "invalid_date":  "Corrupted into a date by a spreadsheet, e.g. '10-Oct' or 'Oct-15'. Original numbers are lost.",
    "invalid_other": "Some other text that is not a number or a number range.",
    "zero":          "'0-0': a salary field was filled in, but with no information.",
    "zero_lower":    "Lower bound is 0 and upper bound is positive, e.g. '0-50000'. Kept separate from 'missing'.",
    "single":        "A single positive number, e.g. '50000' (min = max).",
    "valid_range":   "A normal 'min-max' range with 0 < min <= max.",
    "reversed":      "A range written with min > max, e.g. '60000-40000'; the two numbers are swapped.",
}
# has_salary = 1 ONLY when the posting gives a usable, strictly positive salary, i.e. status is
# 'single', 'valid_range' or 'reversed'. It is 0 for every other status, including 'zero' and
# 'zero_lower'. Those still differ from 'missing' through the salary_status column.
SALARY_USABLE_STATUSES = {"single", "valid_range", "reversed"}

# ----------------------------------------------------------------------------- outliers (Step 2.5)
# Requirement B2: "detect and remove outliers (IQR or Z-score)". Approved 2026-12-05:
# - IQR rule with k = 3.0 (Tukey's "extreme outlier" fence) on both numeric salary features;
# - bounds Q1 - k*IQR and Q3 + k*IQR are learned from TRAINING rows only (missing values ignored);
# - flagged rows are removed from the TRAINING set only, in memory (no file loses rows);
# - test rows and live inputs are NEVER removed and NEVER changed, even outside the bounds.
OUTLIER_STRATEGY = "remove_train"         # the only supported value
OUTLIER_METHOD = "iqr"
OUTLIER_COLS = ["log10_salary_mid", "log10_range_ratio"]
IQR_K = 3.0

# ----------------------------------------------------------------------------- features (Step 2.5)
# Columns of clean.csv used as model inputs. NEVER used: job_id, fraudulent, group ids,
# salary_min_raw / salary_max_raw (raw amounts), and the separate *_clean long-text columns
# (their content enters through text_combined).
TEXT_FEATURE = "text_combined"            # company profile + description + requirements + benefits
TITLE_FEATURE = "title_clean"
CAT_FEATURES = ["employment_type", "required_experience", "required_education", "function", "industry",
                "salary_status", "country", "department", "state", "city"]
SALARY_NUM_FEATURES = ["log10_salary_mid", "log10_range_ratio"]          # median-imputed, scaled
COUNT_NUM_FEATURES = ["len_title", "len_company_profile", "len_description", "len_requirements",
                      "len_benefits", "n_url_placeholders", "n_email_placeholders", "n_phone_placeholders"]
FLAG_FEATURES = [f"is_missing_{c}" for c in MISSING_FLAG_COLS] + BINARY_COLS + ["has_salary"]
FEATURE_INPUT_COLS = [TEXT_FEATURE, TITLE_FEATURE] + CAT_FEATURES + SALARY_NUM_FEATURES + COUNT_NUM_FEATURES + FLAG_FEATURES

MIN_CATEGORY_FREQ = 10                    # categories seen in < 10 training rows -> one "infrequent" column
TFIDF_TEXT_PARAMS = dict(ngram_range=(1, 2), min_df=3, max_df=0.9, max_features=50_000,
                         sublinear_tf=True, stop_words="english", lowercase=False)   # text is already lowercase
TFIDF_TITLE_PARAMS = dict(ngram_range=(1, 2), min_df=2, max_features=5_000, sublinear_tf=True, lowercase=False)

# ----------------------------------------------------------------------------- modelling (Phase 3)
# Model selection uses ONLY the training folds (0, 1, 2, 4) as 4-fold group-aware CV; fold 3 is
# touched exactly once, by evaluate.py, after the final model is chosen and refitted.
# Selection: highest fraud-class F1 on the pooled out-of-fold predictions, each model at its own
# decision threshold tuned on those same out-of-fold predictions (never on fold 3). Tie-break: PR-AUC.
SELECTION_METRIC = "f1"
POSITIVE_LABEL = 1                        # fraudulent
ROC_MAX_POINTS = 101                      # ROC curve points stored for the frontend chart


# ----------------------------------------------------------------------------- logging
def get_logger(name: str) -> logging.Logger:
    """Return a logger that prints to the console and appends to backend/logs/pipeline.log."""
    logger = logging.getLogger(name)
    if logger.handlers:                                      # already configured
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(LOG_DIR / "pipeline.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(file_handler)
    logger.addHandler(console)
    logger.propagate = False
    return logger

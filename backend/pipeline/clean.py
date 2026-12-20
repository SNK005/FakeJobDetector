"""Stage 2: Data cleaning (requirement B2).

No rule in this module learns statistics from the data or looks at the target to decide anything,
which is why it is safe to run before the train/test split (no data leakage). Anything that must be
learned from data (outlier bounds, rare categories, TF-IDF vocabulary, scaling, median filling)
belongs to features.py and is fitted on training rows only (Step 2.5).

What this module does:
0. Removes EXACT duplicate rows (requirement B2): rows identical in every column except job_id.
   Exactly one representative per duplicate group is kept, always the one with the smallest job_id
   (deterministic), and its original job_id is preserved. Broader content-level / near duplicates
   are NOT removed here; they are handled by the group-aware split (split.py, Step 2.4).
1. Detects missing values consistently: NaN, empty or whitespace-only strings (including
   non-breaking spaces) and recognised tokens ("N/A", "NA", "None", "null", "nan").
2. Adds is_missing_<column> indicators BEFORE any filling, so the information is not lost.
3. Normalises the five long text fields (HTML unescape, Unicode NFKC, placeholder tokens,
   splitting glued words, lowercase, whitespace) and counts URL/email/phone placeholders.
4. Cleans categorical fields (whitespace only, original labels kept) and fills missing with "Unknown".
   Meaningful labels such as "Unspecified", "Not Applicable" and "Other" are preserved.
5. Splits location into country / state / city.
6. Parses salary_range into a status plus safe numeric features (no currency conversion,
   no pay-period assumptions, no division by zero). Outliers are NOT capped or removed here.
7. Logs a before/after summary (rows, classes, missing cells, fills, flags, duplicates removed)
   and writes data/processed/clean.csv. Exact duplicates are the ONLY rows ever removed here.

Terminology used in the summary:
- "missing value": the source posting gave no information for a field (NaN, blank or a token).
  Every missing value is either filled with "Unknown" (categorical fields) or represented as an
  intentionally EMPTY text "" (long text fields), and for 11 columns also recorded in is_missing_<col>.
- "intentionally empty text": the agreed representation of a missing long-text field. It is not a
  null; it contributes no words to TF-IDF.
- "null after cleaning": NaN left in the output. Only the salary numeric columns keep NaN on purpose
  (no usable salary); they are filled in Step 2.5 using training-set statistics.

Run from the backend/ folder (after gather):   python -m pipeline.clean
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import config
from pipeline.gather import sha256_of

log = config.get_logger("clean")

# ----------------------------------------------------------------------------- patterns
PLACEHOLDERS = {                                   # anonymisation tokens left by the dataset publishers
    "url":   re.compile(r"#URL_\w+#"),
    "email": re.compile(r"#EMAIL_\w+#"),
    "phone": re.compile(r"#PHONE_\w+#"),
}
# A glued word is where an HTML line break was removed without a space, e.g. "teamWe are".
# We only split when there are at least 2 lowercase letters before AND an uppercase letter followed
# by a lowercase letter after, so words like "iPhone" or "McDonald" are left alone.
# Known trade-off: camel-case names such as "JavaScript" or "LinkedIn" become "java script" / "linked in".
GLUED_WORDS = re.compile(r"(?<=[a-z]{2})(?=[A-Z][a-z])")
GLUED_SENTENCE = re.compile(r"(?<=[a-z][.!?])(?=[A-Z])")      # "the time.We offer" -> "the time. We offer"
WHITESPACE = re.compile(r"\s+")
MONTHS = re.compile(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b")
SALARY_RANGE = re.compile(r"(\d+)\s*-\s*(\d+)")
SALARY_SINGLE = re.compile(r"\d+")


# ----------------------------------------------------------------------------- missing values
def is_missing_value(value) -> bool:
    """True if a value carries no information: None/NaN, blank, whitespace-only or a missing token."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return True
    text = unicodedata.normalize("NFKC", str(value)).strip()
    return text == "" or text.lower() in config.MISSING_TOKENS


# ----------------------------------------------------------------------------- text
def count_placeholders(value) -> dict[str, int]:
    """Count #URL_..#, #EMAIL_..# and #PHONE_..# placeholders in one raw text value."""
    text = "" if is_missing_value(value) else str(value)
    return {name: len(p.findall(text)) for name, p in PLACEHOLDERS.items()}


def normalize_text(value) -> str:
    """Apply the agreed text-normalisation rules. Missing values become an empty string."""
    if is_missing_value(value):
        return ""
    text = str(value)
    for _ in range(3):                             # handles double-escaped entities like "&amp;amp;"
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    text = unicodedata.normalize("NFKC", text)     # non-breaking spaces, curly quotes, etc. -> plain forms
    for name, pattern in PLACEHOLDERS.items():
        text = pattern.sub(f" {name}token ", text)
    text = GLUED_WORDS.sub(" ", text)
    text = GLUED_SENTENCE.sub(" ", text)
    text = text.lower()
    return WHITESPACE.sub(" ", text).strip()


# ----------------------------------------------------------------------------- categoricals
def clean_category(value) -> str:
    """Trim and collapse whitespace but keep the original label (and its capitalisation).
    Missing values become "Unknown"."""
    if is_missing_value(value):
        return config.UNKNOWN
    return WHITESPACE.sub(" ", unicodedata.normalize("NFKC", str(value))).strip()


def split_location(value) -> tuple[str, str, str]:
    """'US, NY, New York' -> ('US', 'NY', 'New York'). Missing parts become "Unknown".
    Anything after the second comma stays in the city part."""
    if is_missing_value(value):
        return config.UNKNOWN, config.UNKNOWN, config.UNKNOWN
    parts = [p for p in str(value).split(",", 2)] + ["", ""]
    return tuple(clean_category(p) for p in parts[:3])


# ----------------------------------------------------------------------------- salary
def parse_salary(value) -> dict:
    """Parse one salary_range value into a status and safe numeric features.

    Returns: salary_status, has_salary, salary_min_raw, salary_max_raw, log10_salary_mid, log10_range_ratio.
    Numeric values are NaN unless the status is usable ('single', 'valid_range', 'reversed').
    The ratio uses only strictly positive numbers, so division by zero cannot happen.
    The raw amounts are kept for transparency only; they are NOT model features (mixed currencies/periods).
    """
    def result(status, lo=np.nan, hi=np.nan):
        usable = status in config.SALARY_USABLE_STATUSES
        return {
            "salary_status": status,
            "has_salary": int(usable),
            "salary_min_raw": lo if usable else np.nan,
            "salary_max_raw": hi if usable else np.nan,
            "log10_salary_mid": float(np.log10((lo + hi) / 2)) if usable else np.nan,
            "log10_range_ratio": float(np.log10(hi / lo)) if usable and lo > 0 else np.nan,
        }

    if is_missing_value(value):
        return result("missing")
    text = unicodedata.normalize("NFKC", str(value)).strip()
    if MONTHS.search(text):
        return result("invalid_date")
    m = SALARY_RANGE.fullmatch(text)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
    elif SALARY_SINGLE.fullmatch(text):
        a = b = float(text)
    else:
        return result("invalid_other")
    lo, hi = min(a, b), max(a, b)
    if hi == 0:
        return result("zero")
    if lo == 0:
        return result("zero_lower")
    if a > b:
        return result("reversed", lo, hi)
    return result("valid_range" if m else "single", lo, hi)


# ----------------------------------------------------------------------------- duplicates
def remove_exact_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Remove rows that are identical in EVERY column except job_id (the label included).

    - Deterministic: in each duplicate group the row with the smallest job_id is kept,
      regardless of the order of rows in the file.
    - Kept rows keep their original job_id and their original relative order.
    - Rows that differ in anything, including the label, are NOT duplicates and are kept.
    Returns (deduplicated DataFrame, table of removed rows with the job_id that represents them).
    """
    key = [c for c in df.columns if c != config.ID_COL]
    ordered = df.sort_values(config.ID_COL, kind="stable")
    is_extra_copy = ordered.duplicated(subset=key, keep="first")
    representative = ordered.groupby(key, dropna=False, sort=False)[config.ID_COL].transform("min")
    removed = pd.DataFrame({
        "removed_job_id": ordered.loc[is_extra_copy, config.ID_COL].astype(int),
        "kept_job_id": representative[is_extra_copy].astype(int),
        config.TARGET: ordered.loc[is_extra_copy, config.TARGET].astype(int),
    }).reset_index(drop=True)
    kept = df.loc[~df.index.isin(ordered.index[is_extra_copy])].reset_index(drop=True)
    return kept, removed


def _class_counts(series: pd.Series) -> dict[str, int]:
    return {"genuine": int((series == 0).sum()), "fraudulent": int((series == 1).sum())}


# ----------------------------------------------------------------------------- whole table
def clean_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Clean a validated DataFrame.

    Returns (clean DataFrame, summary dict, table of removed exact duplicates).
    """
    summary: dict = {"rows_before": len(df), "classes_before": _class_counts(df[config.TARGET])}
    summary["null_cells_before"] = int(df.isna().sum().sum())

    # 0. exact duplicates (the only rows this stage removes)
    df, removed = remove_exact_duplicates(df)
    summary["duplicates_removed"] = len(removed)
    summary["duplicates_removed_classes"] = _class_counts(removed[config.TARGET])
    summary["rows_after_dedup"] = len(df)
    summary["classes_after_dedup"] = _class_counts(df[config.TARGET])

    out = pd.DataFrame({config.ID_COL: df[config.ID_COL].astype(int)})

    # 1. missing values: detect consistently, then add indicators BEFORE filling anything
    nan_in = df.isna().sum()
    missing_mask = df.drop(columns=[config.ID_COL, config.TARGET, *config.BINARY_COLS]).map(is_missing_value)
    summary["null_cells_after_dedup"] = int(nan_in.sum())
    summary["hidden_missing_found"] = {c: int(n) for c, n in (missing_mask.sum() - nan_in[missing_mask.columns]).items() if n}
    summary["missing_after_detection"] = {c: int(n) for c, n in missing_mask.sum().items() if n}
    summary["missing_values_total"] = int(missing_mask.sum().sum())
    for col in config.MISSING_FLAG_COLS:
        out[f"is_missing_{col}"] = missing_mask[col].astype(int)

    # 2. binary flags and target pass through unchanged
    for col in [*config.BINARY_COLS, config.TARGET]:
        out[col] = df[col].astype(int)

    # 3. long text fields
    counts = pd.DataFrame(0, index=df.index, columns=list(PLACEHOLDERS))
    for col in config.TEXT_COLS:
        counts += pd.DataFrame([count_placeholders(v) for v in df[col]], index=df.index)
        out[f"{col}_clean"] = df[col].map(normalize_text)
        out[f"len_{col}"] = out[f"{col}_clean"].str.len()
    for name in PLACEHOLDERS:
        out[f"n_{name}_placeholders"] = counts[name].astype(int)
    out["text_combined"] = (out[[f"{c}_clean" for c in config.COMBINED_TEXT_COLS]]
                            .agg(" ".join, axis=1).str.replace(WHITESPACE, " ", regex=True).str.strip())
    summary["placeholders_total"] = {n: int(counts[n].sum()) for n in PLACEHOLDERS}
    summary["rows_with_glued_words_split"] = int(
        df[config.TEXT_COLS].fillna("").agg(" ".join, axis=1).str.contains(GLUED_WORDS).sum())

    # 4. categorical fields: labels kept, missing -> "Unknown"
    for col in config.CLEAN_CATEGORICAL_COLS:
        out[col] = df[col].map(clean_category)
    summary["preserved_labels"] = {
        "required_education=Unspecified": int((out.required_education == "Unspecified").sum()),
        "required_experience=Not Applicable": int((out.required_experience == "Not Applicable").sum()),
        "employment_type=Other": int((out.employment_type == "Other").sum()),
        "function=Other": int((out.function == "Other").sum()),
    }

    # 5. location -> country / state / city
    loc = pd.DataFrame([split_location(v) for v in df["location"]], index=df.index, columns=["country", "state", "city"])
    out = pd.concat([out, loc], axis=1)

    # 6. salary
    sal = pd.DataFrame([parse_salary(v) for v in df["salary_range"]], index=df.index)
    out = pd.concat([out, sal], axis=1)
    summary["salary_status_counts"] = {s: int((sal.salary_status == s).sum()) for s in config.SALARY_STATUSES}
    summary["has_salary_count"] = int(sal.has_salary.sum())
    summary["log10_range_ratio_available"] = int(sal.log10_range_ratio.notna().sum())

    # 7. after-cleaning summary: how every missing value is now represented
    representation = {}
    for col, n in summary["missing_after_detection"].items():
        if col in config.CLEAN_CATEGORICAL_COLS:
            how = 'filled with "Unknown"'
        elif col in config.TEXT_COLS:
            how = 'intentionally empty text ""'
        elif col == "location":
            how = 'country/state/city = "Unknown"'
        elif col == "salary_range":
            how = 'salary_status = "missing" (numeric salary columns NaN until Step 2.5)'
        else:
            how = "?"
        flag = f"is_missing_{col}" if col in config.MISSING_FLAG_COLS else "(no flag)"
        representation[col] = {"missing": n, "represented_as": how, "flag": flag}
    summary["missing_representation"] = representation
    summary["unknown_values_after"] = {c: int((out[c] == config.UNKNOWN).sum())
                                       for c in [*config.CLEAN_CATEGORICAL_COLS, "country", "state", "city"]}
    summary["empty_text_after"] = {c: int((out[c] == "").sum())
                                   for c in [*(f"{t}_clean" for t in config.TEXT_COLS), "text_combined"]}
    summary["missing_flags_set"] = {f"is_missing_{c}": int(out[f"is_missing_{c}"].sum()) for c in config.MISSING_FLAG_COLS}
    nulls_after = out.isna().sum()
    summary["null_cells_after"] = int(nulls_after.sum())
    summary["null_cells_after_by_column"] = {c: int(n) for c, n in nulls_after.items() if n}

    summary["rows_after_cleaning"] = len(out)
    summary["classes_after_cleaning"] = _class_counts(out[config.TARGET])
    summary["columns_out"] = out.shape[1]
    if summary["rows_after_cleaning"] != summary["rows_after_dedup"]:
        raise RuntimeError("Cleaning removed rows other than exact duplicates. This must never happen.")
    allowed_nulls = {"salary_min_raw", "salary_max_raw", "log10_salary_mid", "log10_range_ratio"}
    if set(summary["null_cells_after_by_column"]) - allowed_nulls:
        raise RuntimeError(f"Unexpected nulls after cleaning: {summary['null_cells_after_by_column']}")
    return out, summary, removed


def load_validated(path: Path) -> pd.DataFrame:
    """Read validated.csv so that ONLY truly empty cells become NaN. Whitespace-only strings and
    tokens are left as text, so clean.py can detect them itself (and count them)."""
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run 'python -m pipeline.gather' first.")
    return pd.read_csv(path, keep_default_na=False, na_values=[""])


def load_clean(path: Path = config.CLEAN_CSV) -> pd.DataFrame:
    """Read clean.csv back correctly. Later steps (split, features, API) should use this.

    CSV files cannot tell an empty string apart from a missing value, so empty cleaned texts come
    back as NaN. Here they are restored to "" (the agreed representation of missing text).
    Categorical columns never contain NaN ("Unknown" is used). The salary numeric columns keep NaN
    on purpose: those are filled in Step 2.5 using training-set statistics.
    """
    df = pd.read_csv(path, keep_default_na=False, na_values=[""])
    text_cols = [f"{c}_clean" for c in config.TEXT_COLS] + ["text_combined"]
    df[text_cols] = df[text_cols].fillna("")
    return df


def log_summary(s: dict) -> None:
    """Print the before/after cleaning summary (requirement B2)."""
    def classes(d):
        return f"genuine {d['genuine']:,} | fraudulent {d['fraudulent']:,}"
    log.info("----- ROWS -----")
    log.info("Rows before cleaning:            %7s  (%s)", f"{s['rows_before']:,}", classes(s["classes_before"]))
    log.info("Exact duplicates removed:        %7s  (%s)", f"{s['duplicates_removed']:,}", classes(s["duplicates_removed_classes"]))
    log.info("Rows after duplicate removal:    %7s  (%s)", f"{s['rows_after_dedup']:,}", classes(s["classes_after_dedup"]))
    log.info("Rows after all cleaning:         %7s  (%s)", f"{s['rows_after_cleaning']:,}", classes(s["classes_after_cleaning"]))
    log.info("----- NULLS / MISSING -----")
    log.info("Null cells before cleaning (raw NaN, all rows):     %s", f"{s['null_cells_before']:,}")
    log.info("Null cells after duplicate removal (raw NaN):       %s", f"{s['null_cells_after_dedup']:,}")
    log.info("Hidden missing values detected (blank/whitespace/tokens): %s", s["hidden_missing_found"])
    log.info("Missing values in total after detection:            %s", f"{s['missing_values_total']:,}")
    for col, r in s["missing_representation"].items():
        log.info("  %-20s %6s missing -> %s; %s", col, f"{r['missing']:,}", r["represented_as"], r["flag"])
    log.info("Missing indicators set to 1: %s", s["missing_flags_set"])
    log.info("'Unknown' values after cleaning (includes blank location parts): %s", s["unknown_values_after"])
    log.info("Intentionally empty text after cleaning (represents missing text, NOT null): %s", s["empty_text_after"])
    log.info("Null cells after cleaning: %s %s (only salary numeric columns, filled in Step 2.5)",
             f"{s['null_cells_after']:,}", s["null_cells_after_by_column"])
    log.info("----- OTHER -----")
    log.info("Preserved labels: %s", s["preserved_labels"])
    log.info("Placeholders counted: %s | rows with glued words split: %s",
             s["placeholders_total"], f"{s['rows_with_glued_words_split']:,}")
    log.info("Salary status: %s | has_salary=1: %s | log10_range_ratio available: %s",
             s["salary_status_counts"], s["has_salary_count"], s["log10_range_ratio_available"])
    log.info("Outlier strategy: %s (outliers are handled in Step 2.5 with training-only bounds)", config.OUTLIER_STRATEGY)


def run_clean(validated_csv: Path = config.VALIDATED_CSV,
              clean_csv: Path = config.CLEAN_CSV,
              manifest_path: Path = config.MANIFEST_JSON,
              raw_path: Path = config.RAW_CSV,
              removed_csv: Path | None = None) -> dict:
    """Run the cleaning stage end to end and return the summary."""
    log.info("=== Stage 2: clean ===")
    raw_hash_before = sha256_of(raw_path)
    if manifest_path.exists():
        expected = json.loads(manifest_path.read_text(encoding="utf-8"))["sha256"]
        if expected != raw_hash_before:
            raise RuntimeError("Raw CSV does not match manifest.json: the dataset has changed.")

    df = load_validated(validated_csv)
    clean, summary, removed = clean_dataframe(df)
    clean_csv.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(clean_csv, index=False)
    removed_csv = removed_csv or validated_csv.parent / config.REMOVED_DUPLICATES_CSV.name
    removed.to_csv(removed_csv, index=False)

    summary["raw_sha256"] = raw_hash_before
    summary["raw_unchanged"] = sha256_of(raw_path) == raw_hash_before
    summary["clean_csv"] = str(clean_csv)
    summary["removed_duplicates_csv"] = str(removed_csv)

    log_summary(summary)
    log.info("Removed duplicates listed in %s (removed_job_id -> kept_job_id)", removed_csv)
    log.info("Columns out: %s | written to %s", summary["columns_out"], clean_csv)
    log.info("Raw CSV SHA-256 unchanged: %s", summary["raw_unchanged"])
    return summary


if __name__ == "__main__":
    run_clean()

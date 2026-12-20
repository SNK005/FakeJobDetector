"""Tests for Stage 2 (pipeline/clean.py).

Run from the backend/ folder:   python -m pytest -v
"""
import math

import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline.clean import (clean_category, clean_dataframe, count_placeholders, is_missing_value,
                            load_clean, normalize_text, parse_salary, remove_exact_duplicates,
                            run_clean, split_location)
from pipeline.gather import run_gather, sha256_of


# ----------------------------------------------------------------------------- missing values
@pytest.mark.parametrize("value", [None, float("nan"), "", "   ", "\xa0\xa0", " \t\n", "N/A", "na", "None", "NULL", "nan"])
def test_values_recognised_as_missing(value):
    assert is_missing_value(value)


@pytest.mark.parametrize("value", ["Unspecified", "Not Applicable", "Other", "0", "0-0", "Data Analyst", "NAB Bank"])
def test_meaningful_values_are_not_missing(value):
    assert not is_missing_value(value)


# ----------------------------------------------------------------------------- text normalisation
def test_html_entities_are_unescaped():
    assert normalize_text("Sales &amp; Marketing") == "sales & marketing"
    assert normalize_text("R&amp;amp;D") == "r&d"                      # double-escaped


def test_non_breaking_spaces_and_whitespace_are_normalised():
    assert normalize_text("Great\xa0team\n\n  culture ") == "great team culture"


def test_glued_words_are_split_but_short_camel_case_is_kept():
    assert normalize_text("Join our teamWe offer benefits") == "join our team we offer benefits"
    assert normalize_text("the right time.We grow") == "the right time. we grow"
    assert normalize_text("iPhone and McDonald") == "iphone and mcdonald"
    assert normalize_text("JavaScript") == "java script"               # documented trade-off


def test_placeholders_become_tokens_and_are_counted():
    raw = "Visit #URL_ab12cd# or mail #EMAIL_99ff# / call #PHONE_0a1b# or #PHONE_cc33#"
    assert normalize_text(raw) == "visit urltoken or mail emailtoken / call phonetoken or phonetoken"
    assert count_placeholders(raw) == {"url": 1, "email": 1, "phone": 2}
    assert count_placeholders(None) == {"url": 0, "email": 0, "phone": 0}


def test_missing_text_becomes_empty_string():
    for value in [None, float("nan"), "  ", "\xa0", "N/A"]:
        assert normalize_text(value) == ""


# ----------------------------------------------------------------------------- categoricals and location
def test_categories_keep_their_labels_and_missing_becomes_unknown():
    assert clean_category("  Not  Applicable ") == "Not Applicable"
    assert clean_category("Unspecified") == "Unspecified"
    assert clean_category("Other") == "Other"
    assert clean_category(None) == "Unknown"
    assert clean_category("   ") == "Unknown"


@pytest.mark.parametrize("raw, expected", [
    ("US, NY, New York", ("US", "NY", "New York")),
    ("US, , ", ("US", "Unknown", "Unknown")),
    ("GB, LND, London, Soho", ("GB", "LND", "London, Soho")),
    ("DE", ("DE", "Unknown", "Unknown")),
    (None, ("Unknown", "Unknown", "Unknown")),
    ("  ", ("Unknown", "Unknown", "Unknown")),
])
def test_split_location(raw, expected):
    assert split_location(raw) == expected


# ----------------------------------------------------------------------------- salary
@pytest.mark.parametrize("raw, status, has_salary", [
    (None, "missing", 0), (float("nan"), "missing", 0), ("   ", "missing", 0),
    ("10-Oct", "invalid_date", 0), ("Oct-15", "invalid_date", 0), ("Jun-18", "invalid_date", 0),
    ("abc", "invalid_other", 0), ("40000-", "invalid_other", 0), ("$40000", "invalid_other", 0),
    ("0-0", "zero", 0), ("0", "zero", 0),
    ("0-50000", "zero_lower", 0), ("50000-0", "zero_lower", 0),
    ("40000", "single", 1),
    ("40000-60000", "valid_range", 1), ("50000-50000", "valid_range", 1),
    ("60000-40000", "reversed", 1),
])
def test_salary_status_and_has_salary(raw, status, has_salary):
    result = parse_salary(raw)
    assert result["salary_status"] == status
    assert result["has_salary"] == has_salary


@pytest.mark.parametrize("raw", [None, "10-Oct", "abc", "0-0", "0", "0-50000", "50000-0"])
def test_unusable_salaries_have_no_numbers(raw):
    """Zero and invalid values never produce a ratio or log, so division by zero cannot happen."""
    result = parse_salary(raw)
    for key in ["salary_min_raw", "salary_max_raw", "log10_salary_mid", "log10_range_ratio"]:
        assert math.isnan(result[key]), key


def test_valid_salary_features():
    r = parse_salary("40000-60000")
    assert r["salary_min_raw"] == 40000 and r["salary_max_raw"] == 60000
    assert r["log10_salary_mid"] == pytest.approx(np.log10(50000))
    assert r["log10_range_ratio"] == pytest.approx(np.log10(1.5))


def test_reversed_range_is_swapped():
    r = parse_salary("60000-40000")
    assert (r["salary_min_raw"], r["salary_max_raw"]) == (40000, 60000)
    assert r["log10_range_ratio"] == pytest.approx(np.log10(1.5))


def test_single_value_and_equal_range_have_ratio_one():
    assert parse_salary("40000")["log10_range_ratio"] == 0.0
    assert parse_salary("50000-50000")["log10_range_ratio"] == 0.0


# ----------------------------------------------------------------------------- whole table
def make_df(rows):
    base = {c: None for c in config.EXPECTED_COLUMNS}
    base.update(title="Analyst", telecommuting=0, has_company_logo=1, has_questions=0, fraudulent=0)
    return pd.DataFrame([{**base, "job_id": i + 1, **r} for i, r in enumerate(rows)])


# ----------------------------------------------------------------------------- exact duplicates
def test_exact_duplicates_are_removed_keeping_smallest_job_id():
    df = make_df([{"description": "A"}, {"description": "B"}, {"description": "A"}, {"description": "A"}])
    df["job_id"] = [30, 10, 20, 5]                          # duplicates of "A": job_ids 30, 20 and 5
    kept, removed = remove_exact_duplicates(df)
    assert sorted(kept.job_id) == [5, 10]                    # smallest job_id of the "A" group is kept
    assert kept.job_id.tolist() == [10, 5]                   # original relative order preserved
    assert sorted(removed.removed_job_id) == [20, 30]
    assert set(removed.kept_job_id) == {5}


def test_deduplication_is_deterministic_regardless_of_row_order():
    df = make_df([{"description": "A"}, {"description": "A"}, {"description": "B"}, {"description": "A"}])
    shuffled = df.sample(frac=1, random_state=7)
    kept1, _ = remove_exact_duplicates(df)
    kept2, _ = remove_exact_duplicates(shuffled)
    assert sorted(kept1.job_id) == sorted(kept2.job_id)


def test_rows_differing_in_any_column_or_label_are_not_duplicates():
    df = make_df([
        {"description": "A"},
        {"description": "A", "location": "US, NY, NYC"},     # differs in location
        {"description": "A", "fraudulent": 1},               # differs only in the label
        {"description": "A "},                                # differs by a trailing space (not exact)
    ])
    kept, removed = remove_exact_duplicates(df)
    assert len(kept) == 4 and removed.empty
    assert kept.fraudulent.tolist() == [0, 0, 1, 0]          # labels untouched


def test_missing_values_count_as_equal_when_comparing_rows():
    df = make_df([{"benefits": None}, {"benefits": float("nan")}])
    kept, removed = remove_exact_duplicates(df)
    assert len(kept) == 1 and len(removed) == 1


def test_clean_dataframe_reports_duplicate_removal():
    df = make_df([{"description": "A"}, {"description": "A", "fraudulent": 1},
                  {"description": "A", "fraudulent": 1}, {"description": "B"}])
    out, summary, removed = clean_dataframe(df)
    assert summary["rows_before"] == 4 and summary["duplicates_removed"] == 1
    assert summary["rows_after_dedup"] == summary["rows_after_cleaning"] == len(out) == 3
    assert summary["classes_before"] == {"genuine": 2, "fraudulent": 2}
    assert summary["classes_after_cleaning"] == {"genuine": 2, "fraudulent": 1}
    assert summary["duplicates_removed_classes"] == {"genuine": 0, "fraudulent": 1}
    # every kept row has exactly the label it had in the input
    labels_in = dict(zip(df.job_id, df.fraudulent))
    assert all(labels_in[j] == f for j, f in zip(out.job_id, out.fraudulent))


def test_null_summary_separates_empty_text_from_nulls():
    df = make_df([{"benefits": "N/A", "salary_range": None}, {"benefits": "Free lunch", "salary_range": "40000-50000"}])
    out, summary, _ = clean_dataframe(df)
    assert summary["empty_text_after"]["benefits_clean"] == 1                 # missing text -> ""
    assert "benefits_clean" not in summary["null_cells_after_by_column"]       # "" is not a null
    assert set(summary["null_cells_after_by_column"]) <= {"salary_min_raw", "salary_max_raw",
                                                          "log10_salary_mid", "log10_range_ratio"}
    assert summary["missing_representation"]["benefits"]["represented_as"] == 'intentionally empty text ""'


def test_clean_dataframe_keeps_rows_and_flags_hidden_missing():
    df = make_df([
        {"company_profile": "\xa0 \xa0", "benefits": "N/A", "required_education": "Unspecified", "salary_range": "0-0"},
        {"company_profile": "We build things", "location": "US, CA, LA", "salary_range": "40000-60000"},
    ])
    out, summary, _ = clean_dataframe(df)
    assert len(out) == 2 and summary["rows_before"] == summary["rows_after_cleaning"] == 2
    assert out.is_missing_company_profile.tolist() == [1, 0]       # nbsp-only profile counts as missing
    assert out.is_missing_benefits.tolist() == [1, 1]
    assert out.company_profile_clean.tolist() == ["", "we build things"]
    assert out.required_education.tolist() == ["Unspecified", "Unknown"]
    assert out.country.tolist() == ["Unknown", "US"]
    assert out.salary_status.tolist() == ["zero", "valid_range"]
    assert out.has_salary.tolist() == [0, 1]
    assert summary["hidden_missing_found"]["company_profile"] == 1


def test_no_missing_values_remain_in_categorical_and_text_columns():
    df = make_df([{}, {"industry": "  ", "function": "Other"}])
    out, _, _ = clean_dataframe(df)
    cat_cols = [*config.CLEAN_CATEGORICAL_COLS, "country", "state", "city", "salary_status"]
    text_cols = [f"{c}_clean" for c in config.TEXT_COLS] + ["text_combined"]
    assert not out[cat_cols + text_cols].isna().any().any()
    assert out.function.tolist() == ["Unknown", "Other"]


# ----------------------------------------------------------------------------- real dataset
@pytest.mark.skipif(not config.RAW_CSV.exists(), reason="raw dataset not downloaded")
def test_real_dataset_end_to_end(tmp_path):
    """gather -> clean on the real CSV, writing only to a temporary folder."""
    before = sha256_of(config.RAW_CSV)
    run_gather(config.RAW_CSV, tmp_path / "interim", tmp_path / "manifest.json")
    summary = run_clean(tmp_path / "interim" / "validated.csv", tmp_path / "clean.csv", tmp_path / "manifest.json")
    clean = load_clean(tmp_path / "clean.csv")
    raw = pd.read_csv(config.RAW_CSV)

    # duplicates: matches an independent pandas count on the raw file
    key = [c for c in raw.columns if c != "job_id"]
    assert summary["duplicates_removed"] == raw.duplicated(subset=key).sum() == 281
    assert summary["rows_before"] == 17_880
    assert summary["rows_after_dedup"] == summary["rows_after_cleaning"] == len(clean) == 17_880 - 281
    # no unique posting lost: every distinct raw posting is still present exactly once
    assert raw.drop_duplicates(subset=key).shape[0] == len(clean)
    # labels unchanged: each kept job_id has the same label as in the raw file
    raw_labels = raw.set_index("job_id").fraudulent
    assert (clean.set_index("job_id").fraudulent == raw_labels.loc[clean.job_id]).all()
    assert summary["classes_before"] == {"genuine": 17_014, "fraudulent": 866}
    assert summary["classes_after_cleaning"]["fraudulent"] == 866 - summary["duplicates_removed_classes"]["fraudulent"]

    # missing / nulls
    assert summary["null_cells_before"] == 70_106
    salary_numeric = ["salary_min_raw", "salary_max_raw", "log10_salary_mid", "log10_range_ratio"]
    assert not clean.drop(columns=salary_numeric).isna().any().any()     # only salary numbers may be NaN
    assert set(summary["null_cells_after_by_column"]) <= set(salary_numeric)
    assert clean.job_id.is_unique

    # salary status counts are consistent with the remaining rows
    assert sum(summary["salary_status_counts"].values()) == len(clean)
    assert summary["has_salary_count"] == (clean.has_salary == 1).sum()
    assert summary["raw_unchanged"] and sha256_of(config.RAW_CSV) == before

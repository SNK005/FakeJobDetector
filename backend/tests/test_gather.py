"""Tests for Stage 1 (pipeline/gather.py).

Run from the backend/ folder:   python -m pytest -v
"""
import math

import pandas as pd
import pytest

from pipeline import config
from pipeline.gather import (check_columns, prepare_records, run_gather, sha256_of,
                             validate_records)


def make_row(**overrides):
    """A minimal valid raw row; individual fields can be overridden per test."""
    row = {c: None for c in config.EXPECTED_COLUMNS}
    row.update(job_id=1, title="Data Analyst", telecommuting=0, has_company_logo=1,
               has_questions=0, fraudulent=0)
    row.update(overrides)
    return row


def reasons(rejected):
    return " | ".join(r["reason"] for r in rejected)


# ----------------------------------------------------------------------------- NaN handling
def test_nan_becomes_none_and_row_is_accepted():
    df = pd.DataFrame([make_row(company_profile=float("nan"), salary_range=float("nan"))])
    records, nan_counts = prepare_records(df)
    assert records[0]["company_profile"] is None
    assert records[0]["salary_range"] is None
    assert nan_counts["company_profile"] == 1
    accepted, rejected = validate_records(records)
    assert len(accepted) == 1 and rejected == []


def test_raw_nan_without_conversion_would_be_rejected():
    """Shows WHY the conversion is needed: a float NaN is not a valid optional string."""
    accepted, rejected = validate_records([make_row(company_profile=math.nan)])
    assert accepted == [] and "company_profile" in reasons(rejected)


def test_all_optional_fields_missing_is_valid():
    accepted, rejected = validate_records([make_row()])
    assert len(accepted) == 1 and rejected == []


# ----------------------------------------------------------------------------- rejection rules
@pytest.mark.parametrize("overrides, field", [
    ({"title": None}, "title"),
    ({"title": "   "}, "title"),
    ({"fraudulent": 2}, "fraudulent"),
    ({"has_company_logo": "yes"}, "has_company_logo"),
    ({"telecommuting": None}, "telecommuting"),
    ({"job_id": -5}, "job_id"),
    ({"job_id": 0}, "job_id"),
])
def test_invalid_rows_are_rejected_with_reason(overrides, field):
    accepted, rejected = validate_records([make_row(**overrides)])
    assert accepted == []
    assert len(rejected) == 1 and field in rejected[0]["reason"]


def test_duplicate_job_ids_are_rejected():
    accepted, rejected = validate_records([make_row(job_id=7), make_row(job_id=7), make_row(job_id=8)])
    assert [m.job_id for m in accepted] == [8]
    assert len(rejected) == 2 and "duplicate" in reasons(rejected)


def test_unexpected_extra_field_is_rejected():
    accepted, rejected = validate_records([make_row(salary_currency="USD")])
    assert accepted == [] and "salary_currency" in reasons(rejected)


def test_wrong_columns_stop_the_run():
    df = pd.DataFrame([make_row()]).drop(columns=["title"])
    with pytest.raises(ValueError, match="title"):
        check_columns(df)


# ----------------------------------------------------------------------------- real dataset
@pytest.mark.skipif(not config.RAW_CSV.exists(), reason="raw dataset not downloaded")
def test_real_dataset_validates_and_raw_file_is_untouched(tmp_path):
    """Runs the full stage on the real CSV, writing outputs to a temporary folder only."""
    before = sha256_of(config.RAW_CSV)
    summary = run_gather(config.RAW_CSV, tmp_path / "interim", tmp_path / "manifest.json")
    assert summary["rows_read"] == 17_880
    assert summary["rows_accepted"] + summary["rows_rejected"] == 17_880
    assert summary["raw_unchanged"] is True
    assert sha256_of(config.RAW_CSV) == before
    validated = pd.read_csv(tmp_path / "interim" / "validated.csv")
    assert list(validated.columns) == config.EXPECTED_COLUMNS
    assert len(validated) == summary["rows_accepted"]

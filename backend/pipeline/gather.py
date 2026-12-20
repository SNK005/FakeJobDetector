"""Stage 1: Data gathering and validation (requirement B1).

What this module does:
1. Reads the original Kaggle CSV (backend/data/raw/fake_job_postings.csv). The file is never modified.
2. Converts pandas' missing-value marker (NaN) into Python ``None`` so that a genuinely missing
   optional field is not mistaken for an invalid value.
3. Validates every row against the Pydantic model ``RawJobPosting``.
4. Checks that every job_id is unique across the whole file.
5. Writes valid rows to data/interim/validated.csv and rejected rows (with the reason) to
   data/interim/rejected.csv. Rejected rows are only listed, never deleted from the raw file.
6. Writes data/raw/manifest.json (file hash, size, row/column counts, source) as the dataset's version record.
7. Verifies the raw file's SHA-256 hash is identical before and after the run.

Run from the backend/ folder:   python -m pipeline.gather

Note on missing values: pandas' default CSV reader treats empty cells and a few literal strings
(e.g. "N/A", "NA", "None") as missing. We keep that default here (9 such literal strings exist, all in
long text fields). Whitespace-only strings are kept as they are; the cleaning stage (clean.py) decides
how to treat them.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from pipeline import config

log = config.get_logger("gather")


# ----------------------------------------------------------------------------- schema
class RawJobPosting(BaseModel):
    """The structure one raw row must have to be accepted.

    Required: job_id (positive integer), title (non-empty text), the three binary flags and the
    target (each exactly 0 or 1). Every other field is optional text: ``None`` means "missing".
    """
    model_config = ConfigDict(extra="forbid")

    job_id: int = Field(gt=0)
    title: str
    location: Optional[str] = None
    department: Optional[str] = None
    salary_range: Optional[str] = None
    company_profile: Optional[str] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    benefits: Optional[str] = None
    telecommuting: Literal[0, 1]
    has_company_logo: Literal[0, 1]
    has_questions: Literal[0, 1]
    employment_type: Optional[str] = None
    required_experience: Optional[str] = None
    required_education: Optional[str] = None
    industry: Optional[str] = None
    function: Optional[str] = None
    fraudulent: Literal[0, 1]

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be empty or whitespace-only")
        return value


# ----------------------------------------------------------------------------- helpers
def sha256_of(path: Path) -> str:
    """SHA-256 fingerprint of a file. If even one byte changes, the fingerprint changes."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_columns(df: pd.DataFrame) -> None:
    """Stop immediately if the file does not have exactly the 18 expected columns."""
    missing = [c for c in config.EXPECTED_COLUMNS if c not in df.columns]
    extra = [c for c in df.columns if c not in config.EXPECTED_COLUMNS]
    if missing or extra:
        raise ValueError(f"Unexpected CSV structure. Missing columns: {missing}; unexpected columns: {extra}")


def prepare_records(df: pd.DataFrame) -> tuple[list[dict], dict[str, int]]:
    """Turn the DataFrame into plain Python dicts, converting every NaN into ``None``.

    Returns the records and the number of NaN -> None conversions per column.
    """
    nan_counts = {c: int(n) for c, n in df.isna().sum().items() if n > 0}
    clean = df.astype(object).where(df.notna(), None)
    return clean.to_dict(orient="records"), nan_counts


def _format_errors(err: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(p) for p in e['loc']) or 'row'}: {e['msg']}" for e in err.errors())


def validate_records(records: list[dict]) -> tuple[list[RawJobPosting], list[dict]]:
    """Validate each record. Returns (accepted models, rejected rows with a 'reason' field).

    Each rejected row also gets 'row_number', its 1-based position among the data rows.
    """
    accepted: list[RawJobPosting] = []
    rejected: list[dict] = []
    for i, rec in enumerate(records, start=1):
        try:
            accepted.append(RawJobPosting.model_validate(rec))
        except ValidationError as err:
            rejected.append({"row_number": i, "reason": _format_errors(err), **rec})

    # Dataset-level rule: job_id must be unique. Every row sharing a duplicated id is rejected.
    id_counts = Counter(m.job_id for m in accepted)
    duplicated = {jid for jid, n in id_counts.items() if n > 1}
    if duplicated:
        keep = []
        for m in accepted:
            if m.job_id in duplicated:
                rejected.append({"row_number": None, "reason": f"job_id: duplicate value {m.job_id}", **m.model_dump()})
            else:
                keep.append(m)
        accepted = keep
    return accepted, rejected


def write_manifest(raw_path: Path, manifest_path: Path, df: pd.DataFrame, raw_hash: str) -> dict:
    """Record what the raw dataset looks like, so any later change to the file is detectable."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    if previous and previous.get("sha256") != raw_hash:
        log.warning("Raw file hash differs from the existing manifest: the dataset file has changed!")
    first_recorded = previous["first_recorded_utc"] if previous and previous.get("sha256") == raw_hash else now
    manifest = {
        "dataset": config.DATASET_NAME,
        "source_url": config.DATASET_SOURCE_URL,
        "file": raw_path.name,
        "version": "v1",
        "sha256": raw_hash,
        "size_bytes": raw_path.stat().st_size,
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "class_counts": {str(k): int(v) for k, v in df[config.TARGET].value_counts().sort_index().items()},
        "missing_cells": int(df.isna().sum().sum()),
        "first_recorded_utc": first_recorded,
        "last_verified_utc": now,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


# ----------------------------------------------------------------------------- main entry point
def run_gather(raw_path: Path = config.RAW_CSV,
               interim_dir: Path = config.INTERIM_DIR,
               manifest_path: Path = config.MANIFEST_JSON) -> dict:
    """Run the whole gathering stage and return a summary dictionary."""
    log.info("=== Stage 1: gather and validate ===")
    log.info("Reading %s (read-only)", raw_path)
    hash_before = sha256_of(raw_path)

    df = pd.read_csv(raw_path)
    check_columns(df)
    log.info("Loaded %s rows x %s columns", f"{len(df):,}", df.shape[1])

    records, nan_counts = prepare_records(df)
    log.info("Converted NaN -> None in %d columns (%s cells): %s",
             len(nan_counts), f"{sum(nan_counts.values()):,}", nan_counts)

    accepted, rejected = validate_records(records)
    reasons = Counter(r["reason"] for r in rejected)

    interim_dir.mkdir(parents=True, exist_ok=True)
    validated_csv = interim_dir / config.VALIDATED_CSV.name
    rejected_csv = interim_dir / config.REJECTED_CSV.name
    pd.DataFrame([m.model_dump() for m in accepted], columns=config.EXPECTED_COLUMNS).to_csv(validated_csv, index=False)
    pd.DataFrame(rejected, columns=["row_number", "reason", *config.EXPECTED_COLUMNS]).to_csv(rejected_csv, index=False)

    manifest = write_manifest(raw_path, manifest_path, df, hash_before)

    hash_after = sha256_of(raw_path)
    if hash_after != hash_before:
        raise RuntimeError("The raw CSV changed during the run. This must never happen.")

    summary = {
        "rows_read": len(df),
        "rows_accepted": len(accepted),
        "rows_rejected": len(rejected),
        "rejection_reasons": dict(reasons),
        "nan_to_none_per_column": nan_counts,
        "raw_sha256": hash_before,
        "raw_unchanged": hash_after == hash_before,
        "validated_csv": str(validated_csv),
        "rejected_csv": str(rejected_csv),
        "manifest": str(manifest_path),
    }
    log.info("Accepted: %s | Rejected: %s", f"{len(accepted):,}", f"{len(rejected):,}")
    for reason, n in reasons.most_common():
        log.info("  rejected %d x  %s", n, reason)
    log.info("Raw CSV SHA-256 unchanged: %s (%s)", summary["raw_unchanged"], hash_before)
    log.info("Manifest: %s rows, %s columns, classes %s, %s missing cells",
             manifest["rows"], manifest["columns"], manifest["class_counts"], f"{manifest['missing_cells']:,}")
    return summary


if __name__ == "__main__":
    run_gather()

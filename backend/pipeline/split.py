"""Group-aware train/test splitting (between Stage 2 cleaning and Stage 3 feature engineering).

Why groups? If two copies of the same job ad (or two ads from the same company) end up on both
sides of the split, the model is tested on something it has effectively already seen, and its
scores look better than they really are (data leakage). So we first put related rows into GROUPS,
then split whole groups, never individual rows.

How groups are built (the target label is NEVER used):
1. Duplicate groups. Two rows are linked if they share either fingerprint:
   - content fingerprint: the five cleaned text fields together (title, company profile,
     description, requirements, benefits);
   - loose fingerprint: cleaned title + cleaned description (only when the description is not empty,
     so two empty descriptions with a common title like "Sales Manager" are not linked).
   Links chain together: if A matches B on content and B matches C on title+description, all three
   form one group ("connected components", computed with scipy).
2. Company groups. Rows with the same non-empty cleaned company profile belong to one company.
   Rows WITHOUT a profile cannot be linked to any company, so each one stays its own company group.
3. Split groups = duplicate links + company links combined, so a split on them keeps every
   duplicate group AND every company group on one side.

Splits produced (approved design: 5-fold group-aware cross-validation, fold 3 = held-out test):
- company_fold: 0-4 from StratifiedGroupKFold(5 folds, fixed seed) on the split groups. Every row
  is in exactly one fold, so across the 5 folds every row is tested exactly once. Used for the
  5-fold group cross-validation and the company-generalisation evaluation (Phase 3).
- split_primary: "train" / "test"; test = fold 3 of the same 5 folds (PRIMARY_TEST_FOLD).

The one-row arithmetic limitation: 17,599 rows is not divisible by 5, so no split of any kind can
give training >= 80% AND test >= 20% exactly (train >= 14,079.2 means test <= 3,519; test >= 3,519.8
means test >= 3,520). Training >= 80% is checked strictly; the test share may fall short of 20% by
less than one row. Fold 3 has 3,519 rows: 80.0045% train / 19.9955% test (80.00 / 20.00 rounded).

Hard checks (validate_splits): every job_id exactly once; training >= 80%; test >= 20% minus less
than one row; no duplicate/company/split group crosses the train/test boundary or spans folds;
the primary test set equals company_fold == PRIMARY_TEST_FOLD when both use the same 5 folds.

Nothing is fitted here: no TF-IDF, scaler, imputer or encoder (that is Step 2.5).

Run from the backend/ folder (after clean):   python -m pipeline.split
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.model_selection import StratifiedGroupKFold

from pipeline import config
from pipeline.clean import load_clean

log = config.get_logger("split")

CONTENT_COLS = [f"{c}_clean" for c in config.TEXT_COLS]
SEP = "\x1f"                                       # separator that never appears in the text


# ----------------------------------------------------------------------------- fingerprints and groups
def content_key(df: pd.DataFrame) -> pd.Series:
    return df[CONTENT_COLS].agg(SEP.join, axis=1)


def loose_key(df: pd.DataFrame) -> pd.Series:
    """title + description; NaN (no link) when the description is empty."""
    return (df["title_clean"] + SEP + df["description_clean"]).where(df["description_clean"] != "")


def company_key(df: pd.DataFrame) -> pd.Series:
    """The cleaned company profile; NaN (no link) when the profile is empty/missing."""
    return df["company_profile_clean"].where(df["company_profile_clean"] != "")


def connected_groups(keys: list[pd.Series]) -> np.ndarray:
    """Return a group number per row: rows sharing ANY key value (directly or through a chain)
    get the same number. NaN keys never link. Numbers are 0..k-1 in order of first appearance."""
    n = len(keys[0])
    rows, links = [np.arange(n)], [np.arange(n)]           # every row is linked to itself
    for key in keys:
        codes, _ = pd.factorize(key, use_na_sentinel=True)  # NaN -> -1
        has_key = codes >= 0
        idx = np.arange(n)[has_key]
        first_row_with_same_key = pd.Series(idx).groupby(codes[has_key]).transform("first").to_numpy()
        rows.append(idx)
        links.append(first_row_with_same_key)
    r, c = np.concatenate(rows), np.concatenate(links)
    graph = coo_matrix((np.ones(len(r), dtype=np.int8), (r, c)), shape=(n, n))
    _, labels = connected_components(graph, directed=False)
    # renumber in order of first appearance so ids are stable and easy to read
    return pd.factorize(labels)[0]


def build_groups(df: pd.DataFrame) -> pd.DataFrame:
    """Build duplicate, company and combined split groups. Uses text only, never the label."""
    ck, lk, mk = content_key(df), loose_key(df), company_key(df)
    return pd.DataFrame({
        config.ID_COL: df[config.ID_COL].to_numpy(),
        "dup_group_id": connected_groups([ck, lk]),
        "company_group_id": connected_groups([mk]),
        "split_group_id": connected_groups([ck, lk, mk]),
    }, index=df.index)


# ----------------------------------------------------------------------------- splitting
def assign_folds(y: np.ndarray, groups: np.ndarray, n_splits: int, seed: int) -> np.ndarray:
    """Fold number (0..n_splits-1) per row from StratifiedGroupKFold. Groups never span folds."""
    folds = np.full(len(y), -1)
    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for k, (_, test_idx) in enumerate(sgkf.split(np.zeros(len(y)), y, groups)):
        folds[test_idx] = k
    assert (folds >= 0).all()
    return folds


def make_splits(clean: pd.DataFrame, seed: int = config.RANDOM_SEED) -> pd.DataFrame:
    """Return the splits table: job_id, group ids, split_primary, company_fold."""
    groups = build_groups(clean)
    y = clean[config.TARGET].to_numpy()
    g = groups["split_group_id"].to_numpy()
    primary_fold = assign_folds(y, g, config.PRIMARY_N_SPLITS, seed)
    groups["split_primary"] = np.where(primary_fold == config.PRIMARY_TEST_FOLD, "test", "train")
    groups["company_fold"] = assign_folds(y, g, config.COMPANY_N_SPLITS, seed)
    return groups.reset_index(drop=True)


# ----------------------------------------------------------------------------- checks and reports
def groups_crossing(splits: pd.DataFrame, group_col: str, side_col: str = "split_primary") -> int:
    """Number of groups that appear on more than one side of a split (must be 0)."""
    return int((splits.groupby(group_col)[side_col].nunique() > 1).sum())


def validate_splits(splits: pd.DataFrame, clean: pd.DataFrame) -> None:
    """Hard checks. Any failure stops the pipeline with a clear error."""
    if not splits[config.ID_COL].is_unique:
        raise ValueError("A job_id appears more than once in the splits.")
    if set(splits[config.ID_COL]) != set(clean[config.ID_COL]):
        missing = set(clean[config.ID_COL]) - set(splits[config.ID_COL])
        added = set(splits[config.ID_COL]) - set(clean[config.ID_COL])
        raise ValueError(f"job_ids differ from the cleaned data: {len(missing)} missing, {len(added)} added.")
    if not set(splits.split_primary) <= {"train", "test"}:
        raise ValueError("split_primary may only contain 'train' and 'test'.")
    # leakage checks first: they matter most
    for col in ["dup_group_id", "company_group_id", "split_group_id"]:
        k = groups_crossing(splits, col)
        if k:
            raise ValueError(f"{k} {col} groups cross the primary train/test boundary.")
        k = groups_crossing(splits, col, "company_fold")
        if k:
            raise ValueError(f"{k} {col} groups span more than one company fold.")
    n = len(splits)
    n_test = int((splits.split_primary == "test").sum())
    train_fraction = (n - n_test) / n
    if train_fraction < config.MIN_TRAIN_FRACTION:
        raise ValueError(f"Training set holds only {train_fraction:.2%} of rows; the requirement is "
                         f"at least {config.MIN_TRAIN_FRACTION:.0%}. Stopping.")
    # test >= 20% of rows, allowing a shortfall of LESS THAN ONE ROW (the arithmetic limitation
    # when the row count is not divisible by 5): n_test > MIN_TEST_FRACTION * n - 1
    if n_test + 1 <= config.MIN_TEST_FRACTION * n + 1e-9:            # 1e-9 guards float rounding
        raise ValueError(f"Test set holds only {n_test} rows ({n_test / n:.4%}); it must be at least "
                         f"{config.MIN_TEST_FRACTION:.0%} of {n} rows, short by less than one row. Stopping.")
    if not splits.company_fold.between(0, config.COMPANY_N_SPLITS - 1).all():
        raise ValueError(f"company_fold must be 0..{config.COMPANY_N_SPLITS - 1} for every row.")
    if (config.PRIMARY_N_SPLITS == config.COMPANY_N_SPLITS and
            not ((splits.split_primary == "test") == (splits.company_fold == config.PRIMARY_TEST_FOLD)).all()):
        raise ValueError(f"The primary test set must equal company_fold == {config.PRIMARY_TEST_FOLD}.")


def class_table(splits: pd.DataFrame, clean: pd.DataFrame, by: str) -> pd.DataFrame:
    """Rows, share of rows, genuine/fraud counts and fraud rate per split or fold."""
    c = clean.set_index(config.ID_COL).loc[splits[config.ID_COL]]
    d = splits.assign(_y=c[config.TARGET].to_numpy(), _profile=(c["company_profile_clean"] != "").to_numpy())
    d["_fraud_company"] = d.company_group_id.where((d._y == 1) & d._profile)
    t = d.groupby(by).agg(rows=("_y", "size"), genuine=("_y", lambda s: int((s == 0).sum())),
                          fraudulent=("_y", "sum"), groups=("split_group_id", "nunique"),
                          fraud_companies=("_fraud_company", "nunique"),
                          fraud_without_profile=("_y", lambda s: int(((s == 1) & ~d.loc[s.index, "_profile"]).sum())))
    t["% of rows"] = (t.rows / len(d) * 100).round(2)
    t["fraud %"] = (t.fraudulent / t.rows * 100).round(2)
    return t[["rows", "% of rows", "genuine", "fraudulent", "fraud %", "groups", "fraud_companies", "fraud_without_profile"]]


def group_report(splits: pd.DataFrame, clean: pd.DataFrame) -> dict:
    y = clean.set_index(config.ID_COL)[config.TARGET].loc[splits[config.ID_COL]].to_numpy()
    has_profile = (clean.set_index(config.ID_COL)["company_profile_clean"].loc[splits[config.ID_COL]] != "").to_numpy()
    out = {}
    for col in ["dup_group_id", "company_group_id", "split_group_id"]:
        sizes = splits[col].value_counts()
        out[col] = {"groups": int(sizes.size), "multi_row_groups": int((sizes > 1).sum()),
                    "rows_in_multi_row_groups": int(sizes[sizes > 1].sum()), "largest_group": int(sizes.iloc[0])}
    out["rows_with_company_profile"] = int(has_profile.sum())
    out["distinct_company_profiles"] = int(splits.loc[has_profile, "company_group_id"].nunique())
    out["fraud_rows_without_profile"] = int(((y == 1) & ~has_profile).sum())
    out["fraud_rows_with_profile"] = int(((y == 1) & has_profile).sum())
    out["distinct_fraud_companies"] = int(splits.loc[(y == 1) & has_profile, "company_group_id"].nunique())
    return out


# ----------------------------------------------------------------------------- entry point
def run_split(clean_csv: Path = config.CLEAN_CSV, splits_csv: Path = config.SPLITS_CSV,
              seed: int = config.RANDOM_SEED) -> dict:
    log.info("=== Group-aware splitting ===")
    clean = load_clean(clean_csv)
    log.info("Input: %s rows, %s fraudulent (from %s)", f"{len(clean):,}", int(clean[config.TARGET].sum()), clean_csv)

    splits = make_splits(clean, seed)
    validate_splits(splits, clean)

    primary = class_table(splits, clean, "split_primary").loc[["train", "test"]]
    folds = class_table(splits, clean, "company_fold")
    groups = group_report(splits, clean)
    fraud_gap = abs(primary.loc["train", "fraud %"] - primary.loc["test", "fraud %"])

    splits_csv.parent.mkdir(parents=True, exist_ok=True)
    splits[[config.ID_COL, "dup_group_id", "company_group_id", "split_group_id",
            "split_primary", "company_fold"]].to_csv(splits_csv, index=False)

    log.info("Groups: duplicate %s | company %s | split (combined) %s",
             groups["dup_group_id"], groups["company_group_id"], groups["split_group_id"])
    log.info("Company profiles: %s rows with a profile (%s distinct); fraud rows with profile %s "
             "(%s distinct companies), WITHOUT profile %s",
             f"{groups['rows_with_company_profile']:,}", f"{groups['distinct_company_profiles']:,}",
             groups["fraud_rows_with_profile"], groups["distinct_fraud_companies"], groups["fraud_rows_without_profile"])
    log.info("PRIMARY split (StratifiedGroupKFold %d folds, seed %d, test = fold %d):\n%s",
             config.PRIMARY_N_SPLITS, seed, config.PRIMARY_TEST_FOLD, primary.to_string())
    n = int(primary.rows.sum())
    log.info("Training share %d / %d = %.4f%% (required >= %.0f%%, strict): OK",
             primary.loc["train", "rows"], n, primary.loc["train", "rows"] / n * 100, config.MIN_TRAIN_FRACTION * 100)
    log.info("Test share %d / %d = %.4f%% (required >= %.0f%%, short by less than one row allowed): OK",
             primary.loc["test", "rows"], n, primary.loc["test", "rows"] / n * 100, config.MIN_TEST_FRACTION * 100)
    if n % config.PRIMARY_N_SPLITS:
        log.info("Note: %d rows is not divisible by %d, so train >= %.0f%% and test >= %.0f%% cannot both hold "
                 "exactly (needs test <= %d and test >= %d rows); training >= 80%% is kept strict.",
                 n, config.PRIMARY_N_SPLITS, config.MIN_TRAIN_FRACTION * 100, config.MIN_TEST_FRACTION * 100,
                 int(n * (1 - config.MIN_TRAIN_FRACTION) + 1e-9), int(np.ceil(n * config.MIN_TEST_FRACTION - 1e-9)))
    if fraud_gap > config.FRAUD_RATIO_WARN_PTS:
        log.warning("Train/test fraud rates differ by %.2f points (> %.1f). Review before continuing.",
                    fraud_gap, config.FRAUD_RATIO_WARN_PTS)
    else:
        log.info("Train/test fraud-rate difference: %.2f points (within %.1f)", fraud_gap, config.FRAUD_RATIO_WARN_PTS)
    log.info("CROSS-VALIDATION / COMPANY folds (StratifiedGroupKFold %d folds; fold %d = primary test):\n%s",
             config.COMPANY_N_SPLITS, config.PRIMARY_TEST_FOLD, folds.to_string())
    log.info("Leakage checks passed: 0 duplicate / company / split groups cross the primary boundary "
             "or span company folds; every job_id appears exactly once.")
    log.info("Wrote %s", splits_csv)
    return {"primary": primary, "folds": folds, "groups": groups, "fraud_gap": fraud_gap, "splits": splits}


if __name__ == "__main__":
    run_split()

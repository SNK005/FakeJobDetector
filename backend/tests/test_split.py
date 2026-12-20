"""Tests for group-aware splitting (pipeline/split.py).

Run from the backend/ folder:   python -m pytest -v
"""
import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline.split import (assign_folds, build_groups, class_table, connected_groups, groups_crossing,
                            make_splits, run_split, validate_splits)


def make_clean(rows):
    """Minimal cleaned-data rows (only the columns split.py uses)."""
    base = {"title_clean": "analyst", "company_profile_clean": "", "description_clean": "",
            "requirements_clean": "", "benefits_clean": "", config.TARGET: 0}
    return pd.DataFrame([{config.ID_COL: i + 1, **base, **r} for i, r in enumerate(rows)])


# ----------------------------------------------------------------------------- grouping rules
def test_content_duplicates_share_a_group():
    df = make_clean([{"description_clean": "same ad"}, {"description_clean": "same ad"}, {"description_clean": "other"}])
    g = build_groups(df)
    assert g.dup_group_id[0] == g.dup_group_id[1] != g.dup_group_id[2]


def test_loose_match_links_rows_with_same_title_and_description():
    df = make_clean([{"description_clean": "ad", "benefits_clean": "x"},
                     {"description_clean": "ad", "benefits_clean": "y"}])      # differ only in benefits
    g = build_groups(df)
    assert g.dup_group_id[0] == g.dup_group_id[1]


def test_links_chain_into_one_group():
    df = make_clean([
        {"title_clean": "a", "description_clean": "d1", "benefits_clean": "x"},   # row 0
        {"title_clean": "a", "description_clean": "d1", "benefits_clean": "y"},   # loose match with 0
        {"title_clean": "a", "description_clean": "d1", "benefits_clean": "y"},   # content match with 1
    ])
    assert build_groups(df).dup_group_id.nunique() == 1


def test_empty_description_does_not_link_rows_with_a_common_title():
    df = make_clean([{"title_clean": "sales manager", "requirements_clean": "r1"},
                     {"title_clean": "sales manager", "requirements_clean": "r2"}])
    g = build_groups(df)
    assert g.dup_group_id[0] != g.dup_group_id[1]


def test_company_groups_and_missing_profiles():
    df = make_clean([{"company_profile_clean": "acme", "description_clean": "1"},
                     {"company_profile_clean": "acme", "description_clean": "2"},
                     {"description_clean": "3"}, {"description_clean": "4"}])     # two rows without profile
    g = build_groups(df)
    assert g.company_group_id[0] == g.company_group_id[1]
    assert g.company_group_id[2] != g.company_group_id[3]                       # no profile -> own group
    assert g.split_group_id[0] == g.split_group_id[1]


def test_groups_do_not_depend_on_the_label():
    df = make_clean([{"description_clean": "ad"}, {"description_clean": "ad"},
                     {"company_profile_clean": "acme", "description_clean": "z"}])
    flipped = df.assign(**{config.TARGET: [1, 0, 1]})
    pd.testing.assert_frame_equal(build_groups(df), build_groups(flipped))


def test_connected_groups_ignores_nan_keys():
    key = pd.Series(["a", np.nan, np.nan, "a"])
    labels = connected_groups([key])
    assert labels[0] == labels[3] and len({labels[1], labels[2], labels[0]}) == 3


# ----------------------------------------------------------------------------- splitting on synthetic data
@pytest.fixture
def synthetic():
    """600 rows with a known structure: rows 0-299 come from 75 companies (4 rows each), rows 450-599
    are duplicate pairs (same ad twice), the rest are unique postings without a profile. ~8% fraud."""
    rows = []
    for i in range(600):
        rows.append({"company_profile_clean": f"company {i // 4}" if i < 300 else "",
                     "description_clean": f"ad {i // 2}" if i >= 450 else f"ad {i}",
                     config.TARGET: int(i % 12 == 0)})
    return make_clean(rows)


def test_synthetic_fixture_has_the_expected_groups(synthetic):
    g = build_groups(synthetic)
    assert g.company_group_id[:300].nunique() == 75
    assert g.dup_group_id[450:].nunique() == 75


def test_split_has_no_crossing_groups_and_enough_training_rows(synthetic):
    s = make_splits(synthetic)
    validate_splits(s, synthetic)                                   # raises on any violation
    assert (s.split_primary == "train").mean() >= config.MIN_TRAIN_FRACTION
    for col in ["dup_group_id", "company_group_id", "split_group_id"]:
        assert groups_crossing(s, col) == 0
        assert groups_crossing(s, col, "company_fold") == 0


def test_config_is_five_fold_cv_with_fold_3_as_test():
    assert config.PRIMARY_N_SPLITS == config.COMPANY_N_SPLITS == 5
    assert config.PRIMARY_TEST_FOLD == 3
    assert config.MIN_TRAIN_FRACTION == 0.80 and config.MIN_TEST_FRACTION == 0.20


def test_primary_test_is_fold_3_and_exactly_20_percent_on_synthetic(synthetic):
    """600 rows is divisible by 5, so here an exact 80/20 is possible (480 / 120)."""
    s = make_splits(synthetic)
    assert (s.split_primary == "train").sum() == 480 and (s.split_primary == "test").sum() == 120
    assert ((s.split_primary == "test") == (s.company_fold == config.PRIMARY_TEST_FOLD)).all()
    assert s.company_fold.value_counts().sort_index().tolist() == [120] * 5
    fraud = synthetic.set_index(config.ID_COL).loc[s[config.ID_COL], config.TARGET].to_numpy()
    assert [int(fraud[s.company_fold.to_numpy() == k].sum()) for k in range(5)] == [10] * 5   # stratified


def test_every_row_is_in_exactly_one_test_fold(synthetic):
    """Across the 5 cross-validation folds every row is tested exactly once."""
    from sklearn.model_selection import StratifiedGroupKFold
    g = build_groups(synthetic).split_group_id.to_numpy()
    y = synthetic[config.TARGET].to_numpy()
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=config.RANDOM_SEED)
    test_idx = np.concatenate([te for _, te in sgkf.split(np.zeros(len(y)), y, g)])
    assert np.array_equal(np.sort(test_idx), np.arange(len(y)))          # each index once, none missing
    folds = assign_folds(y, g, 5, config.RANDOM_SEED)
    assert set(folds) == set(range(5)) and len(folds) == len(y)
    for k in range(5):                                                    # train/test of each fold are disjoint
        assert len(set(g[folds == k]) & set(g[folds != k])) == 0


def test_split_is_reproducible_with_fixed_seed(synthetic):
    pd.testing.assert_frame_equal(make_splits(synthetic), make_splits(synthetic))


def test_different_seed_gives_a_different_but_valid_split(synthetic):
    a, b = make_splits(synthetic, seed=config.RANDOM_SEED), make_splits(synthetic, seed=7)
    assert not a.company_fold.equals(b.company_fold)
    for s in (a, b):
        assert groups_crossing(s, "split_group_id", "company_fold") == 0


def test_every_job_id_once(synthetic):
    s = make_splits(synthetic)
    assert s[config.ID_COL].is_unique and set(s[config.ID_COL]) == set(synthetic[config.ID_COL])


# ----------------------------------------------------------------------------- hard checks must fail loudly
def test_validation_rejects_training_below_80_percent(synthetic):
    s = make_splits(synthetic)
    s = s.assign(split_primary=np.where(s.company_fold.isin([0, 3]), "test", "train"))  # whole folds: only 60% train
    with pytest.raises(ValueError, match="at least 80%"):
        validate_splits(s, synthetic)


def test_validation_rejects_test_below_20_percent_by_a_full_row(synthetic):
    s = make_splits(synthetic)
    singleton = s.split_group_id.map(s.split_group_id.value_counts()) == 1     # avoid creating leakage
    one_test_row = s.index[(s.split_primary == "test") & singleton][0]
    s.loc[one_test_row, "split_primary"] = "train"                # 119 / 600: short by a whole row
    with pytest.raises(ValueError, match="Test set holds only 119 rows"):
        validate_splits(s, synthetic)


def _manual_splits(n, n_test):
    """Hand-made splits: n singleton groups, the first n_test rows in fold 3 (test), the rest in 0/1/2/4."""
    other = np.array([0, 1, 2, 4])
    fold = np.where(np.arange(n) < n_test, 3, other[np.arange(n) % 4])
    s = pd.DataFrame({config.ID_COL: np.arange(1, n + 1), "dup_group_id": np.arange(n),
                      "company_group_id": np.arange(n), "split_group_id": np.arange(n),
                      "split_primary": np.where(fold == 3, "test", "train"), "company_fold": fold})
    return s, pd.DataFrame({config.ID_COL: np.arange(1, n + 1)})


def test_one_row_arithmetic_limitation_is_accepted():
    """With 599 rows (like 17,599, not divisible by 5) train >= 80% needs test <= 119.2 -> 119, and
    test >= 20% needs test >= 119.8 -> 120. No whole number satisfies both, so test = 119 (short of
    20% by 0.8 rows) must be accepted, while train >= 80% stays strict."""
    n = 599
    assert [t for t in range(n + 1) if (n - t) >= 0.8 * n and t >= 0.2 * n] == []   # impossible exactly
    s, clean = _manual_splits(n, 119)
    validate_splits(s, clean)                                    # 480 train (80.13%) / 119 test: accepted
    s, clean = _manual_splits(n, 120)                            # 479 train = 79.97%: strict check fails
    with pytest.raises(ValueError, match="at least 80%"):
        validate_splits(s, clean)
    s, clean = _manual_splits(n, 118)                            # short of 20% by 1.8 rows: fails
    with pytest.raises(ValueError, match="Test set holds only 118 rows"):
        validate_splits(s, clean)


def test_validation_rejects_test_set_that_is_not_fold_3():
    s, clean = _manual_splits(599, 119)
    # swap the folds of row 0 (test, fold 3) and row 1 (train, fold 1) without changing split_primary:
    # sizes stay valid, but the test set is no longer exactly fold 3
    s.loc[0, "company_fold"], s.loc[1, "company_fold"] = 1, 3
    with pytest.raises(ValueError, match="must equal company_fold == 3"):
        validate_splits(s, clean)


def test_validation_rejects_missing_duplicated_or_added_ids(synthetic):
    s = make_splits(synthetic)
    with pytest.raises(ValueError, match="more than once"):
        validate_splits(pd.concat([s, s.iloc[[0]]]), synthetic)
    with pytest.raises(ValueError, match="1 missing"):
        validate_splits(s.iloc[1:], synthetic)


def test_validation_rejects_a_group_crossing_the_boundary(synthetic):
    s = make_splits(synthetic)
    big = s.split_group_id.value_counts().index[0]                 # a multi-row group
    rows = s.index[s.split_group_id == big]
    s.loc[rows[0], "split_primary"] = "test" if s.loc[rows[0], "split_primary"] == "train" else "train"
    with pytest.raises(ValueError, match="cross the primary"):
        validate_splits(s, synthetic)


def test_class_table_counts_are_correct(synthetic):
    s = make_splits(synthetic)
    t = class_table(s, synthetic, "split_primary")
    assert t.rows.sum() == len(synthetic)
    assert t.fraudulent.sum() == synthetic[config.TARGET].sum()
    assert (t.genuine + t.fraudulent == t.rows).all()
    test_ids = s.loc[s.split_primary == "test", config.ID_COL]
    assert t.loc["test", "fraudulent"] == synthetic.set_index(config.ID_COL).loc[test_ids, config.TARGET].sum()


# ----------------------------------------------------------------------------- real dataset
@pytest.mark.skipif(not config.RAW_CSV.exists(), reason="raw dataset not downloaded")
def test_real_dataset_split(tmp_path):
    """gather -> clean -> split on the real CSV, writing only to a temporary folder."""
    from pipeline.clean import load_clean, run_clean
    from pipeline.gather import run_gather

    run_gather(config.RAW_CSV, tmp_path / "interim", tmp_path / "manifest.json")
    run_clean(tmp_path / "interim" / "validated.csv", tmp_path / "clean.csv", tmp_path / "manifest.json")
    result = run_split(tmp_path / "clean.csv", tmp_path / "splits.csv")
    clean = load_clean(tmp_path / "clean.csv")
    out = pd.read_csv(tmp_path / "splits.csv")

    assert list(out.columns) == [config.ID_COL, "dup_group_id", "company_group_id", "split_group_id",
                                 "split_primary", "company_fold"]          # ids and assignments only
    assert len(out) == len(clean) == 17_599
    assert out[config.ID_COL].is_unique and set(out[config.ID_COL]) == set(clean[config.ID_COL])
    # approved design: 5-fold group CV, fold 3 = held-out test; 17,599 is not divisible by 5, so the
    # test set is 3,519 rows (19.9955%, short of 20% by 0.8 rows) and training 14,080 (80.0045%)
    assert (out.split_primary == "train").sum() == 14_080 and (out.split_primary == "test").sum() == 3_519
    assert (out.split_primary == "train").mean() >= 0.80
    assert (out.split_primary == "test").sum() > 0.20 * len(out) - 1
    assert ((out.split_primary == "test") == (out.company_fold == 3)).all()
    assert out.company_fold.value_counts().sort_index().tolist() == [3_520, 3_520, 3_520, 3_519, 3_520]
    for col in ["dup_group_id", "company_group_id", "split_group_id"]:
        assert groups_crossing(out, col) == 0
        assert groups_crossing(out, col, "company_fold") == 0
    primary = result["primary"]
    assert primary.rows.sum() == 17_599 and primary.fraudulent.sum() == 856
    assert primary.loc["train", "fraudulent"] == 685 and primary.loc["test", "fraudulent"] == 171
    assert result["fraud_gap"] <= config.FRAUD_RATIO_WARN_PTS
    assert set(out.company_fold) == set(range(config.COMPANY_N_SPLITS))
    # reproducible: a second run gives the identical file
    run_split(tmp_path / "clean.csv", tmp_path / "splits_again.csv")
    pd.testing.assert_frame_equal(out, pd.read_csv(tmp_path / "splits_again.csv"))

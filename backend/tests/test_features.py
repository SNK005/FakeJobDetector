"""Tests for Stage 3 feature engineering (pipeline/features.py). No model is trained.

Run from the backend/ folder:   python -m pytest -v
"""
import hashlib

import joblib
import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline.features import (FORBIDDEN_FEATURE_COLS, build_preprocessor, check_no_test_rows, feature_inputs,
                               fit_iqr_bounds, fit_preprocessor, flag_outliers, load_bundle, load_train_test,
                               remove_train_outliers, run_features, transform)

N_TRAIN, N_TEST = 160, 40


# ----------------------------------------------------------------------------- synthetic data
def make_rows(n_train=N_TRAIN, n_test=N_TEST):
    """Cleaned-data rows with every column features.py needs, plus a known structure:
    - rows 0-2 of the training part have extreme salaries (to be removed);
    - training employment_type has a rare category 'Rare' (3 rows); test has an unseen one;
    - test text contains a word ('zebraonly') that never appears in training."""
    n = n_train + n_test
    rng = np.random.default_rng(0)
    rows = []
    for i in range(n):
        is_test = i >= n_train
        has_sal = i % 2 == 0
        mid = 4.5 + rng.normal(0, 0.1) if has_sal else np.nan
        ratio = 0.15 + rng.normal(0, 0.02) if has_sal else np.nan
        if i in (0, 2):
            mid = 9.0                                      # extreme training salary
        if i == 4:
            ratio = 3.0                                    # extreme training range ratio
        if is_test and i == n_train:
            mid = 9.5                                      # extreme TEST salary: must stay
        emp = ["Full-time", "Part-time", "Unknown"][i % 3]
        if i in (1, 3, 5):
            emp = "Rare"
        if is_test and i == n_train + 1:
            emp = "NeverSeenInTraining"
        text = f"role{i % 10} skill{i % 7} team{i % 5}" + (" zebraonly" if is_test else "")
        if i == 7:
            text = ""                                      # empty text must give a zero TF-IDF row
        rows.append({
            config.ID_COL: i + 1, config.TARGET: int(i % 8 == 0),
            "title_clean": f"engineer level{i % 4}", "company_profile_clean": f"company {i % 3}",
            "description_clean": text, "requirements_clean": "requirements", "benefits_clean": "benefits",
            "text_combined": text,
            "employment_type": emp, "required_experience": ["Entry level", "Unknown"][i % 2],
            "required_education": "Unknown", "function": ["Sales", "Engineering"][i % 2],
            "industry": "Unknown", "salary_status": "valid_range" if has_sal else "missing",
            "country": ["US", "GB", "NA"][i % 3],        # 'NA' = Namibia, must stay a real category
            "department": "Unknown", "state": "Unknown", "city": ["London", "Unknown"][i % 2],
            "log10_salary_mid": mid, "log10_range_ratio": ratio,
            "salary_min_raw": 1.0, "salary_max_raw": 2.0,
            **{c: int(rng.integers(0, 2000)) for c in config.COUNT_NUM_FEATURES},
            **{c: int((i + j) % 2) for j, c in enumerate(config.FLAG_FEATURES)},
        })
    df = pd.DataFrame(rows)
    df["has_salary"] = df.log10_salary_mid.notna().astype(int)
    split = np.where(np.arange(n) < n_train, "train", "test")
    fold = np.where(split == "test", 3, np.array([0, 1, 2, 4])[np.arange(n) % 4])
    splits = pd.DataFrame({config.ID_COL: df[config.ID_COL], "split_primary": split, "company_fold": fold})
    return df, splits


@pytest.fixture
def data():
    df, splits = make_rows()
    train = df[splits.split_primary == "train"].reset_index(drop=True)
    test = df[splits.split_primary == "test"].reset_index(drop=True)
    return train, test


@pytest.fixture
def files(tmp_path):
    df, splits = make_rows()
    df.to_csv(tmp_path / "clean.csv", index=False)
    splits.to_csv(tmp_path / "splits.csv", index=False)
    return tmp_path


def run_on(folder, sub="out"):
    out = folder / sub
    return run_features(folder / "clean.csv", folder / "splits.csv", out / "pre.joblib", out / "report.json",
                        out / "removed.csv")


# ----------------------------------------------------------------------------- IQR outliers
def test_iqr_bounds_match_hand_calculation():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5, 6, 7, 8, 9]})
    b = fit_iqr_bounds(df, ["a"], k=3.0)["a"]
    assert (b["q1"], b["q3"], b["iqr"]) == (3.0, 7.0, 4.0)
    assert (b["lower"], b["upper"]) == (3.0 - 12.0, 7.0 + 12.0)


def test_iqr_ignores_missing_values_and_never_flags_them():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5, 6, 7, 8, 9, np.nan, np.nan]})
    b = fit_iqr_bounds(df, ["a"], k=3.0)
    assert b["a"]["n_values"] == 9 and b["a"]["lower"] == -9.0
    assert not flag_outliers(df, b)["any"].iloc[-2:].any()


def test_value_on_the_bound_is_kept_and_beyond_is_flagged():
    b = {"a": {"lower": -9.0, "upper": 19.0}}
    f = flag_outliers(pd.DataFrame({"a": [-9.0, 19.0, -9.01, 19.01]}), b)
    assert f["a"].tolist() == [False, False, True, True]


def test_zero_iqr_and_all_missing_columns():
    df = pd.DataFrame({"a": [5.0] * 8 + [6.0], "b": [np.nan] * 9})
    b = fit_iqr_bounds(df, ["a", "b"], k=3.0)
    assert b["a"]["lower"] == b["a"]["upper"] == 5.0              # IQR = 0: anything else is an outlier
    assert b["b"]["lower"] is None
    f = flag_outliers(df, b)
    assert f["a"].sum() == 1 and f["b"].sum() == 0


def test_removal_uses_union_of_columns_and_counts_by_class(data):
    train, _ = data
    bounds = fit_iqr_bounds(train)
    kept, audit, s = remove_train_outliers(train, bounds)
    assert set(audit[config.ID_COL]) == {1, 3, 5}                 # rows 0, 2 (salary) and 4 (range ratio)
    assert s["rows_removed"] == 3 and s["rows_after"] == len(kept) == N_TRAIN - 3
    assert s["fraud_removed"] == int(train.loc[[0, 2, 4], config.TARGET].sum())
    assert s["genuine_removed"] + s["fraud_removed"] == 3
    assert s["per_column"]["log10_salary_mid"]["above"] == 2 and s["per_column"]["log10_range_ratio"]["above"] == 1
    assert (audit["log10_salary_mid_side"].iloc[:2] == "above").all()


def test_test_rows_are_never_removed_or_changed(files):
    r = run_on(files)
    _, test = load_train_test(files / "clean.csv", files / "splits.csv")
    assert len(r["test"]) == N_TEST and r["X_test"].shape[0] == N_TEST
    pd.testing.assert_frame_equal(r["test"], test)
    assert r["report"]["outliers"]["test_rows_outside_bounds_kept"] == 1          # the 9.5 test salary stays
    assert r["test"].log10_salary_mid.max() == 9.5


def test_bounds_and_all_fitted_values_ignore_the_test_rows(files):
    """Changing every test row's salary, category and text must not change anything learned."""
    a = run_on(files, "a")["bundle"]
    df, splits = make_rows()
    test = splits.split_primary == "test"
    df.loc[test, "log10_salary_mid"] = 99.0
    df.loc[test, "employment_type"] = "OnlyInTest"
    df.loc[test, "text_combined"] = "completely different words"
    df.loc[test, "len_description"] = 10 ** 6
    df.to_csv(files / "clean.csv", index=False)
    b = run_on(files, "b")["bundle"]
    assert a["outlier"]["bounds"] == b["outlier"]["bounds"]
    pa, pb = a["preprocessor"].named_transformers_, b["preprocessor"].named_transformers_
    assert pa["text"].vocabulary_ == pb["text"].vocabulary_
    np.testing.assert_array_equal(pa["text"].idf_, pb["text"].idf_)
    for blk in ["salary", "counts"]:
        np.testing.assert_array_equal(pa[blk]["impute"].statistics_, pb[blk]["impute"].statistics_)
        np.testing.assert_array_equal(pa[blk]["scale"].mean_, pb[blk]["scale"].mean_)
    assert [list(c) for c in pa["cat"].categories_] == [list(c) for c in pb["cat"].categories_]
    assert a["fit_job_ids_sha256"] == b["fit_job_ids_sha256"]


def test_fitting_on_test_rows_is_refused(data):
    train, test = data
    check_no_test_rows(train, test)                                # fine
    with pytest.raises(ValueError, match="Leakage"):
        check_no_test_rows(pd.concat([train, test.iloc[[0]]]), test)


def test_only_remove_train_strategy_is_accepted(files, monkeypatch):
    monkeypatch.setattr(config, "OUTLIER_STRATEGY", "cap")
    with pytest.raises(ValueError, match="only 'remove_train'"):
        run_on(files)


# ----------------------------------------------------------------------------- imputation, log1p, scaling
@pytest.fixture
def fitted(data):
    train, test = data
    kept, _, _ = remove_train_outliers(train, fit_iqr_bounds(train))
    return fit_preprocessor(kept), kept, test


def test_imputer_uses_training_medians_and_fills_test_gaps(fitted):
    pre, kept, test = fitted
    sal = pre.named_transformers_["salary"]
    np.testing.assert_allclose(sal["impute"].statistics_, kept[config.SALARY_NUM_FEATURES].median().to_numpy())
    one = test.iloc[[1]].copy()                                    # a test row WITHOUT a salary (odd index)
    assert one.log10_salary_mid.isna().all()
    out = sal.transform(one[config.SALARY_NUM_FEATURES])
    expected = (sal["impute"].statistics_ - sal["scale"].mean_) / sal["scale"].scale_
    np.testing.assert_allclose(out[0], expected)
    assert np.isfinite(pre.transform(feature_inputs(test)).data).all()


def test_scaled_training_columns_have_mean_0_and_std_1(fitted):
    pre, kept, _ = fitted
    for blk, cols in [("salary", config.SALARY_NUM_FEATURES), ("counts", config.COUNT_NUM_FEATURES)]:
        z = pre.named_transformers_[blk].transform(kept[cols])
        np.testing.assert_allclose(z.mean(axis=0), 0, atol=1e-9)
        np.testing.assert_allclose(z.std(axis=0), 1, atol=1e-9)


def test_counts_use_log1p_then_training_scaler(fitted):
    pre, kept, test = fitted
    cnt = pre.named_transformers_["counts"]
    logged = np.log1p(kept[config.COUNT_NUM_FEATURES].to_numpy(float))
    np.testing.assert_allclose(cnt["scale"].mean_, logged.mean(axis=0))
    row = test[config.COUNT_NUM_FEATURES].iloc[[0]]
    expected = (np.log1p(row.to_numpy(float)) - logged.mean(axis=0)) / logged.std(axis=0)
    np.testing.assert_allclose(cnt.transform(row), expected)


def test_test_values_outside_bounds_are_not_clipped(fitted):
    pre, kept, test = fitted
    sal = pre.named_transformers_["salary"]
    z = sal.transform(test[config.SALARY_NUM_FEATURES].iloc[[0]])[0, 0]   # the 9.5 test salary
    assert z == pytest.approx((9.5 - sal["scale"].mean_[0]) / sal["scale"].scale_[0])


# ----------------------------------------------------------------------------- one-hot encoding
def test_onehot_groups_rare_and_handles_unseen_categories(fitted):
    pre, _, test = fitted
    names = list(pre.get_feature_names_out())
    assert "cat__employment_type_infrequent_sklearn" in names       # 'Rare' (3 training rows) grouped
    assert "cat__employment_type_Rare" not in names
    assert "cat__employment_type_Unknown" in names                   # 'Unknown' stays a real category
    assert "cat__country_NA" in names                                # Namibia is not read as missing
    unseen = test.iloc[[1]]
    assert unseen.employment_type.iloc[0] == "NeverSeenInTraining"
    X = pre.transform(feature_inputs(unseen)).toarray()[0]           # no error
    col = names.index("cat__employment_type_infrequent_sklearn")
    assert X[col] == 1.0                                             # unseen -> infrequent column


# ----------------------------------------------------------------------------- TF-IDF
def test_tfidf_vocabulary_comes_from_training_only(fitted):
    pre, kept, _ = fitted
    vocab = pre.named_transformers_["text"].vocabulary_
    assert "zebraonly" not in vocab                                  # appears only in test rows
    assert "role1" in vocab and any(" " in t for t in vocab)        # unigrams and word pairs learned
    df_counts = {t: sum(t in d.split() for d in kept.text_combined) for t in vocab if " " not in t}
    assert min(df_counts.values()) >= config.TFIDF_TEXT_PARAMS["min_df"]


def test_tfidf_rows_are_l2_normalised_and_empty_text_is_a_zero_row(fitted):
    pre, kept, _ = fitted
    Xt = pre.named_transformers_["text"].transform(kept.text_combined)
    norms = np.sqrt(np.asarray(Xt.multiply(Xt).sum(axis=1))).ravel()
    empty = (kept.text_combined == "").to_numpy()
    assert empty.sum() == 1
    np.testing.assert_allclose(norms[~empty], 1.0)
    assert norms[empty][0] == 0.0


# ----------------------------------------------------------------------------- flags and the whole preprocessor
def test_flags_pass_through_unchanged(fitted):
    pre, kept, _ = fitted
    names = list(pre.get_feature_names_out())
    X = pre.transform(feature_inputs(kept)).toarray()
    cols = [names.index(f"flags__{c}") for c in config.FLAG_FEATURES]
    np.testing.assert_array_equal(X[:, cols], kept[config.FLAG_FEATURES].to_numpy())


def test_output_is_sparse_finite_with_unique_allowed_feature_names(fitted):
    pre, kept, test = fitted
    names = list(pre.get_feature_names_out())
    for df in (kept, test):
        X = pre.transform(feature_inputs(df))
        assert hasattr(X, "tocsr") and X.shape == (len(df), len(names))
        assert np.isfinite(X.data).all()
    assert len(names) == len(set(names))
    structured = {n.split("__", 1)[1] for n in names if n.split("__")[0] in {"salary", "counts", "flags"}}
    assert not structured & set(FORBIDDEN_FEATURE_COLS)
    assert config.TARGET not in config.FEATURE_INPUT_COLS and config.ID_COL not in config.FEATURE_INPUT_COLS


def test_at_least_three_distinct_fitted_transformations(fitted):
    """Requirement B3."""
    pre, _, _ = fitted
    kinds = set()
    for name, est, _ in pre.transformers_:
        steps = est.named_steps.values() if hasattr(est, "named_steps") else [est]
        kinds |= {type(s).__name__ for s in steps if s != "passthrough"}
    assert {"TfidfVectorizer", "OneHotEncoder", "SimpleImputer", "StandardScaler", "FunctionTransformer"} <= kinds


def test_preprocessor_does_not_use_the_label(data):
    train, _ = data
    flipped = train.assign(**{config.TARGET: 1 - train[config.TARGET]})
    a = fit_preprocessor(train).transform(feature_inputs(train))
    b = fit_preprocessor(flipped).transform(feature_inputs(flipped))
    assert (a != b).nnz == 0


def test_fitting_is_deterministic(data):
    train, _ = data
    a = fit_preprocessor(train).transform(feature_inputs(train))
    b = fit_preprocessor(train).transform(feature_inputs(train))
    assert (a != b).nnz == 0


def test_build_preprocessor_is_unfitted():
    from sklearn.exceptions import NotFittedError
    from sklearn.utils.validation import check_is_fitted
    with pytest.raises(NotFittedError):
        check_is_fitted(build_preprocessor())


def test_saved_bundle_round_trip_gives_identical_output(files):
    r = run_on(files)
    bundle = load_bundle(files / "out" / "pre.joblib")
    assert (transform(bundle, r["test"]) != r["X_test"]).nnz == 0
    assert bundle["fit_rows"] == N_TRAIN - 3 and bundle["outlier"]["k"] == 3.0
    assert bundle["n_features"] == r["X_train"].shape[1] == sum(bundle["block_sizes"].values())
    assert set(pd.read_csv(files / "out" / "removed.csv")[config.ID_COL]) == {1, 3, 5}
    assert (files / "out" / "report.json").exists()


def test_missing_input_column_is_reported(fitted):
    pre, kept, _ = fitted
    with pytest.raises(ValueError, match="missing feature columns"):
        feature_inputs(kept.drop(columns=["city"]))


# ----------------------------------------------------------------------------- real dataset
@pytest.mark.skipif(not config.RAW_CSV.exists(), reason="raw dataset not downloaded")
def test_real_dataset_features(tmp_path):
    """gather -> clean -> split -> features on the real CSV, writing only to a temporary folder."""
    from pipeline.clean import run_clean
    from pipeline.gather import run_gather
    from pipeline.split import run_split

    raw_hash = hashlib.sha256(config.RAW_CSV.read_bytes()).hexdigest()
    run_gather(config.RAW_CSV, tmp_path / "interim", tmp_path / "manifest.json")
    run_clean(tmp_path / "interim" / "validated.csv", tmp_path / "clean.csv", tmp_path / "manifest.json")
    run_split(tmp_path / "clean.csv", tmp_path / "splits.csv")
    r = run_features(tmp_path / "clean.csv", tmp_path / "splits.csv", tmp_path / "pre.joblib",
                     tmp_path / "report.json", tmp_path / "removed.csv")
    rep = r["report"]
    o = rep["outliers"]
    assert o["rows_before"] == 14_080 and o["rows_removed"] == 213 and o["rows_after"] == 13_867
    assert o["genuine_removed"] == 174 and o["fraud_removed"] == 39 and o["fraud_after"] == 646
    assert o["per_column"]["log10_salary_mid"]["flagged"] == 163
    assert o["per_column"]["log10_range_ratio"]["flagged"] == 54
    assert rep["split"]["test_rows"] == 3_519 and rep["split"]["test_fraud"] == 171
    assert r["X_train"].shape[0] == 13_867 and r["X_test"].shape[0] == 3_519
    assert r["X_train"].shape[1] == r["X_test"].shape[1] == rep["features"]["n_features"]
    assert rep["features"]["blocks"]["salary"] == 2 and rep["features"]["blocks"]["counts"] == 8
    assert rep["features"]["blocks"]["flags"] == 15
    assert not set(r["train_fit"][config.ID_COL]) & set(r["test"][config.ID_COL])
    assert hashlib.sha256(config.RAW_CSV.read_bytes()).hexdigest() == raw_hash
    assert joblib.load(tmp_path / "pre.joblib")["fit_rows"] == 13_867

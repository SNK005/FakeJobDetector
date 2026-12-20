"""Read-only evaluation of the risk categories and the rule-based warning checker on the held-out test set.

Inputs (read only, nothing is modified):
    artifacts/test_predictions.csv   the saved Phase 3 test scores (job_id, fraudulent, score, predicted)
    artifacts/model.joblib           only to read the decision threshold
    data/raw/fake_job_postings.csv   raw posting text for the rule checker
Output: artifacts/analysis_evaluation.json (a new report file) and a printed summary.

Nothing is tuned here. The risk bands (0.20 / threshold) and the rules were fixed before this script
was run; this only REPORTS how they behave on the test postings. No model is trained or re-scored.

Run from the backend/ folder:   python -m scripts.evaluate_analysis
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.risk import LOW_UPPER, risk_level
from app.scam_rules import RULES, RULES_VERSION, TEXT_FIELDS, check_posting
from pipeline import config

OUTPUT_JSON = config.ARTIFACTS_DIR / "analysis_evaluation.json"


def _rate(a: int, b: int) -> float | None:
    return None if b == 0 else round(a / b, 4)


def evaluate(test_csv: Path = config.TEST_PREDICTIONS_CSV, raw_csv: Path = config.RAW_CSV,
             model_path: Path = config.MODEL_JOBLIB) -> dict:
    threshold = float(joblib.load(model_path)["threshold"])
    test = pd.read_csv(test_csv)
    raw = pd.read_csv(raw_csv, usecols=[config.ID_COL, *TEXT_FIELDS], dtype=str, keep_default_na=False)
    raw[config.ID_COL] = raw[config.ID_COL].astype(int)
    df = test.merge(raw, on=config.ID_COL, how="left", validate="one_to_one")
    if df[TEXT_FIELDS].isna().all(axis=1).any():
        raise ValueError("some test job_ids were not found in the raw CSV")

    # ---- risk bands (model probability only)
    df["risk"] = [risk_level(float(s), threshold) for s in df["score"]]
    consistent = bool(((df["risk"] == "high") == (df["predicted"] == 1)).all())
    n_fraud_total = int(df[config.TARGET].sum())
    bands = {}
    for level in ["low", "uncertain", "high"]:
        g = df[df["risk"] == level]
        nf = int(g[config.TARGET].sum())
        bands[level] = {"postings": int(len(g)), "fraudulent": nf, "genuine": int(len(g) - nf),
                        "fraud_rate": _rate(nf, len(g)), "share_of_all_fraud": _rate(nf, n_fraud_total),
                        "share_of_postings": _rate(len(g), len(df))}

    # ---- rule checker (independent of the model)
    hits, flags, any_warning = [], [], []
    for _, row in df.iterrows():
        res = check_posting({f: row[f] for f in TEXT_FIELDS})
        hits.append({w["rule_id"] for w in res["warnings"]})
        flags.append(res["n_high"] > 0)
        any_warning.append(bool(res["warnings"]))
    df["manual_review"], df["any_warning"] = flags, any_warning
    y = df[config.TARGET].to_numpy() == 1
    n_f, n_g = int(y.sum()), int((~y).sum())
    per_rule = {}
    for rule in RULES:
        has = np.array([rule.id in h for h in hits])
        per_rule[rule.id] = {"category": rule.category, "severity": rule.severity,
                             "fraud_hits": int((has & y).sum()), "fraud_rate": _rate(int((has & y).sum()), n_f),
                             "genuine_hits": int((has & ~y).sum()), "genuine_rate": _rate(int((has & ~y).sum()), n_g)}
    mr = df["manual_review"].to_numpy()
    aw = df["any_warning"].to_numpy()
    missed = (df["predicted"].to_numpy() == 0) & y                          # frauds the model labelled genuine
    rules_summary = {
        "any_warning": {"fraud": int((aw & y).sum()), "fraud_rate": _rate(int((aw & y).sum()), n_f),
                        "genuine": int((aw & ~y).sum()), "genuine_rate": _rate(int((aw & ~y).sum()), n_g)},
        "manual_review_flag": {"fraud": int((mr & y).sum()), "fraud_rate": _rate(int((mr & y).sum()), n_f),
                               "genuine": int((mr & ~y).sum()), "genuine_rate": _rate(int((mr & ~y).sum()), n_g),
                               "precision": _rate(int((mr & y).sum()), int(mr.sum()))},
        "model_missed_fraud": {"count": int(missed.sum()), "with_manual_review_flag": int((missed & mr).sum()),
                               "with_any_warning": int((missed & aw).sum())},
        "flag_by_risk_level": {lvl: dict(Counter(df.loc[df["risk"] == lvl, "manual_review"].map({True: "flagged", False: "not_flagged"})))
                               for lvl in ["low", "uncertain", "high"]},
    }
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "test_postings": int(len(df)), "test_fraudulent": n_f, "threshold": threshold,
        "risk_bands": {"definition": {"low": f"p < {LOW_UPPER}", "uncertain": f"{LOW_UPPER} <= p < threshold",
                                      "high": "p >= threshold"}, "label_and_risk_consistent": consistent, "bands": bands},
        "rules": {"version": RULES_VERSION, "fields": TEXT_FIELDS, "summary": rules_summary, "per_rule": per_rule},
        "notes": ["Bands and rules were fixed before this evaluation and were not tuned on these results.",
                  "The raw dataset replaces e-mail addresses and links with placeholders, so the personal_email rule "
                  "cannot match in this data.",
                  "The test set is one company-grouped fold (fold 3) with 4.86% fraudulent postings."],
    }
    return report


def main() -> None:
    report = evaluate()
    OUTPUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    b = report["risk_bands"]["bands"]
    print(f"Test postings: {report['test_postings']} ({report['test_fraudulent']} fraudulent), threshold {report['threshold']:.4f}")
    print(f"Label and risk level consistent: {report['risk_bands']['label_and_risk_consistent']}")
    print(f"{'band':<10}{'postings':>9}{'fraud':>7}{'fraud rate':>12}{'share of fraud':>16}")
    for k, v in b.items():
        print(f"{k:<10}{v['postings']:>9}{v['fraudulent']:>7}{v['fraud_rate']:>12.2%}{v['share_of_all_fraud']:>16.2%}")
    s = report["rules"]["summary"]
    print(f"Any rule warning: fraud {s['any_warning']['fraud']} ({s['any_warning']['fraud_rate']:.2%}), "
          f"genuine {s['any_warning']['genuine']} ({s['any_warning']['genuine_rate']:.2%})")
    m = s["manual_review_flag"]
    print(f"Manual-review flag: fraud {m['fraud']} ({m['fraud_rate']:.2%}), genuine {m['genuine']} ({m['genuine_rate']:.2%}), "
          f"precision {m['precision']}")
    print(f"Model-missed frauds: {s['model_missed_fraud']}")
    print(f"Flag by risk level: {s['flag_by_risk_level']}")
    print(f"{'rule':<22}{'fraud hits':>11}{'genuine hits':>13}")
    for rid, r in report["rules"]["per_rule"].items():
        print(f"{rid:<22}{r['fraud_hits']:>11}{r['genuine_hits']:>13}")
    print(f"Saved {OUTPUT_JSON}")


if __name__ == "__main__":
    main()

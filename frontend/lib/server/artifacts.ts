// Reads the Phase 3 artifacts for the PUBLIC model documentation (SSG) and leaderboard (ISR) pages.
// These pages are public by design (requirement A2: "Model accuracy documentation page — public"),
// so they read the saved results at build / revalidation time instead of the protected /metrics API.
// Imported only from Server Components (app/model, app/leaderboard).
import { readFile } from "node:fs/promises";
import path from "node:path";

import type { MetricsDocument } from "@/lib/types";

const DIR = path.resolve(/*turbopackIgnore: true*/ process.cwd(), "data/artifacts");

async function readJson<T>(name: string): Promise<T | null> {
  try {
    return JSON.parse(await readFile(path.join(DIR, name), "utf-8")) as T;
  } catch {
    return null;
  }
}

export interface CvFold {
  validation_fold: number;
  fit_rows: number;
  validation_rows: number;
  validation_fraud: number;
  outliers_removed: number;
}

export interface CvModel {
  description: string;
  threshold: number;
  oof: { precision: number; recall: number; f1: number; roc_auc: number; pr_auc: number; accuracy: number };
  fold_f1: Record<string, number>;
  fold_f1_mean: number;
  fold_f1_std: number;
}

export interface CvResults {
  created_at: string;
  training_rows: number;
  cv_folds: number[];
  held_out_fold_untouched: number;
  selection_rule: string;
  selected_model: string;
  folds: CvFold[];
  models: Record<string, CvModel>;
  final_fit: { rows: number; outliers_removed: number; fraud_outliers_removed: number; n_features: number };
}

export interface FeaturesReport {
  outliers: {
    k: number;
    rows_removed: number;
    genuine_removed: number;
    fraud_removed: number;
    bounds: Record<string, { lower: number; upper: number; n_values: number }>;
  };
  features: { n_features: number; blocks: Record<string, number> };
  transformations_fitted_on_training_only: string[];
}

export const loadCvResults = () => readJson<CvResults>("cv_results.json");
export const loadMetrics = () => readJson<MetricsDocument>("metrics.json");
export const loadFeaturesReport = () => readJson<FeaturesReport>("features_report.json");

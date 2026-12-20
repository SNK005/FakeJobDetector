// Types mirroring the FastAPI response models (backend/app/schemas.py).

export type Role = "user" | "admin";
export type Label = "fraudulent" | "genuine";

export interface User {
  id: string;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  updated_at?: string | null;
}

export interface JobPostingInput {
  title: string;
  description: string;
  company_profile?: string | null;
  requirements?: string | null;
  benefits?: string | null;
  location?: string | null;
  department?: string | null;
  salary_range?: string | null;
  employment_type?: string | null;
  required_experience?: string | null;
  required_education?: string | null;
  industry?: string | null;
  function?: string | null;
  telecommuting: boolean;
  has_company_logo: boolean;
  has_questions: boolean;
}

export interface PredictionResult {
  label: Label;
  is_fraudulent: boolean;
  fraud_probability: number;
  confidence: number;
  threshold: number;
  model_version: string;
}

// ---- analysis stored with new predictions (null for older records)
export interface FeatureContribution {
  feature: string;
  label: string;
  block: string;
  value: number;
  /** Averaged calibrated model-score units, NOT percentage points of probability. */
  contribution: number;
}

export interface ModelExplanation {
  method: string;
  score_units: string;
  base_score: number;
  total_score: number;
  other_features_contribution: number;
  n_active_features: number;
  towards_fraudulent: FeatureContribution[];
  towards_genuine: FeatureContribution[];
  models: { decision: number; calibrated_score: number; probability: number }[];
  probability_from_models: number;
  limitations: string[];
}

export type Severity = "high" | "medium";
export type RiskLevel = "low" | "uncertain" | "high";

export interface RuleWarning {
  rule_id: string;
  category: string;
  category_label: string;
  severity: Severity;
  title: string;
  explanation: string;
  field: string;
  start: number;
  end: number;
  matched_text: string;
  source: "rule";
}

export interface RuleCheck {
  rules_version: string;
  source: "rule";
  warnings: RuleWarning[];
  ignored_negated: RuleWarning[];
  n_high: number;
  n_medium: number;
  note: string;
}

export interface RiskAssessment {
  level: RiskLevel;
  label: string;
  description: string;
  source: "model";
  probability: number;
  bands: { low_below: number; high_from: number };
  version: string;
}

export interface GuidanceItem {
  title: string;
  text: string;
  sources: string[];
  trigger: "rule" | "risk" | "general";
  category: string | null;
}

export interface SafetyGuidance {
  items: GuidanceItem[];
  sources: Record<string, { name: string; url: string }>;
  version: string;
  note: string;
}

export interface PredictionAnalysis {
  analysis_version: string;
  risk: RiskAssessment;
  manual_review: { recommended: boolean; source: "rule"; reason: string | null };
  explanation: ModelExplanation | null;
  warnings: RuleCheck;
  guidance: SafetyGuidance;
}

export interface Prediction {
  id: string;
  user_id: string;
  username: string;
  input: JobPostingInput;
  result: PredictionResult;
  /** Missing or null for predictions saved before the analysis feature. */
  analysis?: PredictionAnalysis | null;
  feedback: Label | null;
  notes: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
}

export interface ConfusionMatrix {
  tn: number;
  fp: number;
  fn: number;
  tp: number;
  matrix: number[][];
}

export interface ClassificationMetrics {
  threshold: number;
  n: number;
  n_fraud: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  macro_f1: number;
  roc_auc: number | null;
  pr_auc: number | null;
  confusion_matrix: ConfusionMatrix;
}

export interface CvModelSummary {
  description: string;
  threshold: number;
  oof_accuracy: number;
  oof_precision: number;
  oof_recall: number;
  oof_f1: number;
  oof_macro_f1: number;
  oof_roc_auc: number;
  oof_pr_auc: number;
  fold_f1_mean: number;
  fold_f1_std: number;
}

export interface MetricsDocument {
  model_version: string;
  model_name: string;
  model_description: string;
  evaluated_at: string;
  stored_at?: string;
  test_set: { fold: number; rows: number; fraud: number; genuine: number };
  train_set: { rows_fitted: number; outliers_removed: number };
  threshold: { value: number; chosen_by: string };
  metrics: ClassificationMetrics;
  metrics_at_0_5: ClassificationMetrics;
  roc_curve: { fpr: number[]; tpr: number[]; thresholds: (number | null)[]; auc: number };
  pr_curve: { precision: number[]; recall: number[]; average_precision: number };
  cv_summary: Record<string, CvModelSummary>;
}

export interface MetricsHistoryItem {
  model_version: string;
  model_name: string;
  evaluated_at: string;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  roc_auc: number;
}

export interface ModelInfo {
  loaded: boolean;
  model_name?: string;
  model_version?: string;
  model_description?: string;
  threshold?: number;
  n_features?: number;
  trained_rows?: number;
  loaded_at?: string;
  error?: string | null;
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: { field: string; message: string }[] };
}

import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PredictionAnalysisView } from "@/components/analysis/PredictionAnalysisView";
import { MatchExcerpt } from "@/components/analysis/WarningSignsCard";
import { PredictionItem } from "@/components/PredictionItem";
import type { Prediction, PredictionAnalysis } from "@/lib/types";

const description = "Earn $5000 weekly. We never charge recruitment fees. Send your bank details.";
const start = description.indexOf("bank details");

const analysis: PredictionAnalysis = {
  analysis_version: "analysis-v1",
  risk: { level: "high", label: "High risk", description: "At or above the threshold.", source: "model", probability: 0.93,
    bands: { low_below: 0.2, high_from: 0.4712 }, version: "risk-v1" },
  manual_review: { recommended: true, source: "rule", reason: "1 serious rule-based warning sign found in the text. This is independent of the model's prediction." },
  explanation: {
    method: "exact", score_units: "averaged calibrated model score (not probability)", base_score: -3.1, total_score: 2.5,
    other_features_contribution: 1.2, n_active_features: 40,
    towards_fraudulent: [{ feature: "title__data entry", label: 'Words "data entry" in the job title', block: "Job title", value: 0.6, contribution: 0.833 }],
    towards_genuine: [{ feature: "flags__telecommuting", label: "Marked as remote / telecommuting", block: "Posting structure", value: 1, contribution: -0.234 }],
    models: [{ decision: 1, calibrated_score: 3, probability: 0.9 }, { decision: 1, calibrated_score: 3, probability: 0.94 }, { decision: 1, calibrated_score: 3, probability: 0.95 }],
    probability_from_models: 0.93, limitations: ["Contributions are in model-score units. They are not percentage points of probability."],
  },
  warnings: {
    rules_version: "rules-v1", source: "rule", n_high: 1, n_medium: 0, note: "separate",
    warnings: [{ rule_id: "bank_details", category: "financial_details", category_label: "Asks for bank or card details", severity: "high",
      title: "Requests bank or card details", explanation: "Do not share these.", field: "description", start, end: start + 12,
      matched_text: "bank details", source: "rule" }],
    ignored_negated: [{ rule_id: "named_fee", category: "payment_request", category_label: "Asks the job seeker to pay", severity: "high",
      title: "Recruitment, registration or training fee", explanation: "x", field: "description", start: description.indexOf("recruitment fees"),
      end: description.indexOf("recruitment fees") + 16, matched_text: "recruitment fees", source: "rule" }],
  },
  guidance: {
    version: "guidance-v1", note: "General safety advice; it does not state that this posting is a scam.",
    sources: { ftc: { name: "U.S. Federal Trade Commission — Job Scams", url: "https://consumer.ftc.gov/articles/job-scams" } },
    items: [{ title: "Protect your bank and card details", text: "Do not share bank details.", sources: ["ftc"], trigger: "rule", category: "financial_details" },
      { title: "Verify before you reply", text: "Research the company.", sources: ["ftc"], trigger: "risk", category: "high" }],
  },
};

const base: Prediction = {
  id: "p1", user_id: "u1", username: "alice",
  input: { title: "Data Entry Clerk", description, telecommuting: true, has_company_logo: false, has_questions: false } as Prediction["input"],
  result: { label: "fraudulent", is_fraudulent: true, fraud_probability: 0.93, confidence: 0.93, threshold: 0.4712, model_version: "v1" },
  feedback: null, notes: null, created_at: "2026-12-06T10:00:00Z",
};

describe("PredictionAnalysisView", () => {
  it("shows the four separate sections for a new prediction", () => {
    render(<PredictionAnalysisView prediction={{ ...base, analysis }} />);
    expect(screen.getByRole("heading", { name: "Risk level" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Model evidence" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Warning signs (rule-based, not used by the model)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Job-seeker safety guidance" })).toBeInTheDocument();
    expect(screen.getAllByText("High risk").length).toBeGreaterThan(0);
    expect(screen.getByText("Manual review recommended.")).toBeInTheDocument();
  });

  it("keeps model evidence and rule warnings apart", () => {
    render(<PredictionAnalysisView prediction={{ ...base, analysis }} />);
    const evidence = screen.getByRole("heading", { name: "Model evidence" }).closest("div.rounded-xl") as HTMLElement;
    const warnings = screen.getByRole("heading", { name: /Warning signs/ }).closest("div.rounded-xl") as HTMLElement;
    expect(within(evidence).getByText('Words "data entry" in the job title')).toBeInTheDocument();
    expect(within(evidence).queryByText("Requests bank or card details")).toBeNull();
    expect(within(warnings).getByText("Requests bank or card details")).toBeInTheDocument();
    expect(within(warnings).queryByText(/data entry/)).toBeNull();
    expect(within(evidence).getByText("+0.833")).toBeInTheDocument();          // score units, no % sign
    expect(within(evidence).queryByText(/0\.833\s*%/)).toBeNull();
  });

  it("highlights the matched phrase and lists negated mentions separately", () => {
    render(<PredictionAnalysisView prediction={{ ...base, analysis }} />);
    const marks = document.querySelectorAll("mark");
    expect([...marks].map((m) => m.textContent)).toContain("bank details");
    expect(screen.getByText("1 negated mention ignored")).toBeInTheDocument();
  });

  it("shows a notice instead of the sections for an older prediction", () => {
    render(<PredictionAnalysisView prediction={{ ...base, analysis: null }} />);
    expect(screen.getByText(/not available for this older prediction/)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Model evidence" })).toBeNull();
    render(<PredictionAnalysisView prediction={base} />);                       // field missing entirely
    expect(screen.getAllByText(/not available for this older prediction/)).toHaveLength(2);
  });

  it("handles a prediction whose explanation could not be computed", () => {
    render(<PredictionAnalysisView prediction={{ ...base, analysis: { ...analysis, explanation: null } }} />);
    expect(screen.getByText(/explanation could not be computed/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Risk level" })).toBeInTheDocument();
  });
});

describe("MatchExcerpt", () => {
  it("renders nothing for an invalid span", () => {
    const { container } = render(<MatchExcerpt text="short" start={2} end={50} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("PredictionItem details", () => {
  const noop = async () => {};
  it("shows the risk badge and expands the analysis", async () => {
    render(<PredictionItem prediction={{ ...base, analysis }} onSave={noop} onDelete={noop} />);
    expect(screen.getByText("High risk")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Model evidence" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Show details/ }));
    expect(screen.getByRole("heading", { name: "Model evidence" })).toBeInTheDocument();
  });

  it("still renders an old history record without analysis", async () => {
    render(<PredictionItem prediction={base} onSave={noop} onDelete={noop} />);
    expect(screen.getByText("Fraudulent")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Show details/ }));
    expect(screen.getByText(/not available for this older prediction/)).toBeInTheDocument();
  });
});

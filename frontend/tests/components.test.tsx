import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ConfusionMatrixChart } from "@/components/charts/ConfusionMatrixChart";
import { MetricsBarChart } from "@/components/charts/MetricsBarChart";
import { Pagination } from "@/components/Pagination";
import { PredictionForm, toPayload, EMPTY_FORM } from "@/components/PredictionForm";
import { PredictionResultCard } from "@/components/PredictionResultCard";

describe("ConfusionMatrixChart", () => {
  it("renders the four cells with their counts", () => {
    render(<ConfusionMatrixChart matrix={{ tn: 3333, fp: 15, fn: 75, tp: 96, matrix: [[3333, 15], [75, 96]] }} />);
    expect(screen.getByTestId("cm-tn")).toHaveTextContent("3,333");
    expect(screen.getByTestId("cm-fp")).toHaveTextContent("15");
    expect(screen.getByTestId("cm-fn")).toHaveTextContent("75");
    expect(screen.getByTestId("cm-tp")).toHaveTextContent("96");
  });
});

describe("MetricsBarChart", () => {
  it("describes every bar in its accessible label", () => {
    render(<MetricsBarChart data={[{ name: "Accuracy", value: 0.9744 }, { name: "F1", value: 0.6809 }]} />);
    expect(screen.getByRole("img")).toHaveAccessibleName("Accuracy 97.4%, F1 68.1%");
  });
});

describe("PredictionResultCard", () => {
  it("shows the verdict and probability", () => {
    render(<PredictionResultCard result={{ label: "fraudulent", is_fraudulent: true, fraud_probability: 0.83, confidence: 0.83, threshold: 0.47, model_version: "v1" }} />);
    expect(screen.getByText("Likely fraudulent")).toBeInTheDocument();
    expect(screen.getByRole("meter", { name: "Fraud probability" })).toHaveAttribute("aria-valuenow", "83");
  });
});

describe("Pagination", () => {
  it("is hidden for a single page and navigates between pages", async () => {
    const { container, rerender } = render(<Pagination skip={0} limit={10} total={5} onChange={() => {}} />);
    expect(container).toBeEmptyDOMElement();
    const onChange = vi.fn();
    rerender(<Pagination skip={10} limit={10} total={25} onChange={onChange} />);
    expect(screen.getByText("11–20 of 25")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /next/i }));
    await userEvent.click(screen.getByRole("button", { name: /previous/i }));
    expect(onChange.mock.calls).toEqual([[20], [0]]);
  });
});

describe("PredictionForm", () => {
  it("blocks submission and shows errors when required fields are empty", async () => {
    const onSubmit = vi.fn();
    render(<PredictionForm onSubmit={onSubmit} submitting={false} />);
    await userEvent.click(screen.getByRole("button", { name: /analyse posting/i }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText("Job title is required.")).toBeInTheDocument();
    expect(screen.getByText("Job description is required.")).toBeInTheDocument();
  });

  it("submits a cleaned payload (empty fields become null)", async () => {
    const onSubmit = vi.fn();
    render(<PredictionForm onSubmit={onSubmit} submitting={false} />);
    await userEvent.type(screen.getByLabelText(/job title/i), "  Sales Associate ");
    await userEvent.type(screen.getByLabelText(/job description/i), "Help customers in our downtown store every weekend.");
    await userEvent.click(screen.getByLabelText(/has company logo/i));
    await userEvent.click(screen.getByRole("button", { name: /analyse posting/i }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
    const payload = onSubmit.mock.calls[0][0];
    expect(payload).toMatchObject({ title: "Sales Associate", location: null, salary_range: null, has_company_logo: true, telecommuting: false });
  });

  it("toPayload keeps booleans and trims strings", () => {
    expect(toPayload({ ...EMPTY_FORM, title: " a ", telecommuting: true })).toMatchObject({ title: "a", description: null, telecommuting: true });
  });
});

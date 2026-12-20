// Shared chart styling for the dark theme. Text uses text tokens; marks use lime (highlight) or metallic grey.
export const CHART = {
  lime: "#b9ff39",
  metal: "#8e9a92",
  grid: "#223027",
  axis: "#78837b",
  label: "#a0aaa2",
  text: "#f1f5ef",
  reference: "#56645a",
  cursor: "rgba(185, 255, 57, 0.06)",
} as const;

export const tooltipStyle = {
  contentStyle: {
    background: "#18211b",
    border: "1px solid #3a4a3f",
    borderRadius: 10,
    boxShadow: "0 12px 32px -12px rgba(0,0,0,0.8)",
    fontSize: 12,
    color: CHART.text,
    padding: "8px 12px",
  },
  labelStyle: { color: CHART.label, marginBottom: 2 },
  itemStyle: { color: CHART.text },
} as const;

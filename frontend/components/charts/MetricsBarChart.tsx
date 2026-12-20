"use client";

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { CHART, tooltipStyle } from "@/components/charts/theme";

export interface MetricBar {
  /** Stable unique key (e.g. the model key). Display names may repeat, so `name` alone is not a safe React key. */
  id?: string;
  name: string;
  value: number;
}

const MIN_PX_PER_BAR = 80; // below this the chart scrolls horizontally instead of squeezing the labels

/** X-axis label that wraps at spaces (one word per line), so every label stays readable. */
function WrappedTick({ x: xIn = 0, y: yIn = 0, payload }: { x?: number | string; y?: number | string; payload?: { value?: unknown } }) {
  const x = Number(xIn);
  const y = Number(yIn);
  const words = String(payload?.value ?? "").split(" ");
  return (
    <text x={x} y={y} textAnchor="middle" fontSize={12} fill={CHART.label}>
      {words.map((w, i) => (
        <tspan key={`${w}-${i}`} x={x} dy={i === 0 ? 12 : 14}>{w}</tspan>
      ))}
    </text>
  );
}

/** Single-series bar chart. One colour per series: bars are metallic grey, and the bar whose id (or name)
 *  equals `highlightId` is lime. Without `highlightId` every bar is lime. Bar identity comes from the axis labels. */
export function MetricsBarChart({ data, highlightId }: { data: MetricBar[]; highlightId?: string }) {
  const fillFor = (d: MetricBar) => (highlightId === undefined || (d.id ?? d.name) === highlightId ? CHART.lime : CHART.metal);
  return (
    <div className="w-full overflow-x-auto" role="img" aria-label={data.map((d) => `${d.name} ${(d.value * 100).toFixed(1)}%`).join(", ")}>
      <div className="h-72" style={{ minWidth: data.length * MIN_PX_PER_BAR + 44 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 24, right: 8, bottom: 4, left: 0 }} barCategoryGap="28%">
          <CartesianGrid strokeDasharray="2 4" vertical={false} stroke={CHART.grid} />
          <XAxis dataKey="name" interval={0} height={40} tick={(props) => <WrappedTick {...props} />} axisLine={{ stroke: CHART.grid }} tickLine={false} />
          <YAxis domain={[0, 1]} tickFormatter={(v: number) => `${Math.round(v * 100)}%`} tick={{ fontSize: 11, fill: CHART.axis }}
            axisLine={false} tickLine={false} width={44} />
          <Tooltip formatter={(v) => [`${(Number(v) * 100).toFixed(2)}%`, "Value"]} cursor={{ fill: CHART.cursor }} {...tooltipStyle} />
          <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={56} isAnimationActive={false}>
            {data.map((d, i) => (
              <Cell key={d.id ?? `${d.name}-${i}`} fill={fillFor(d)} fillOpacity={fillFor(d) === CHART.lime ? 1 : 0.7} />
            ))}
            <LabelList dataKey="value" position="top" formatter={(v) => `${(Number(v) * 100).toFixed(1)}%`}
              style={{ fontSize: 12, fill: CHART.text, fontWeight: 600 }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      </div>
    </div>
  );
}

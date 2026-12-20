"use client";

import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { CHART, tooltipStyle } from "@/components/charts/theme";

export function RocCurveChart({ fpr, tpr, auc }: { fpr: number[]; tpr: number[]; auc: number }) {
  const data = fpr.map((x, i) => ({ fpr: x, tpr: tpr[i] }));
  return (
    <div className="relative h-72 w-full" role="img" aria-label={`ROC curve, area under the curve ${auc.toFixed(3)}`}>
      <p className="pointer-events-none absolute bottom-14 right-6 z-10 rounded-md border border-primary/30 bg-background/80 px-2.5 py-1 font-mono text-xs text-primary backdrop-blur" aria-hidden>
        AUC {auc.toFixed(3)}
      </p>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 24, left: 4 }}>
          <defs>
            <linearGradient id="roc-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={CHART.lime} stopOpacity={0.18} />
              <stop offset="100%" stopColor={CHART.lime} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="2 4" stroke={CHART.grid} />
          <XAxis dataKey="fpr" type="number" domain={[0, 1]} tickFormatter={(v: number) => v.toFixed(1)}
            label={{ value: "False positive rate", position: "insideBottom", offset: -12, fontSize: 12, fill: CHART.label }}
            tick={{ fontSize: 11, fill: CHART.axis }} axisLine={{ stroke: CHART.grid }} tickLine={false} />
          <YAxis type="number" domain={[0, 1]} tickFormatter={(v: number) => v.toFixed(1)}
            label={{ value: "True positive rate", angle: -90, position: "insideLeft", fontSize: 12, fill: CHART.label }}
            tick={{ fontSize: 11, fill: CHART.axis }} axisLine={{ stroke: CHART.grid }} tickLine={false} />
          <Tooltip formatter={(v) => [Number(v).toFixed(3), "TPR"]} labelFormatter={(v) => `FPR ${Number(v).toFixed(3)}`}
            cursor={{ stroke: CHART.reference, strokeDasharray: "3 3" }} {...tooltipStyle} />
          <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke={CHART.reference} strokeDasharray="4 4" />
          <Area type="stepAfter" dataKey="tpr" stroke="none" fill="url(#roc-fill)" isAnimationActive={false} tooltipType="none" />
          <Line type="stepAfter" dataKey="tpr" name="TPR" stroke={CHART.lime} strokeWidth={2} dot={false}
            activeDot={{ r: 4, fill: CHART.lime, stroke: "#090d0b", strokeWidth: 2 }} isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

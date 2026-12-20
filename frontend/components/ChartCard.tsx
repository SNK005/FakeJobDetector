import type { ReactNode } from "react";

import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { cn } from "@/lib/utils";

/** Card wrapper for every chart: title, description, optional footer note. */
export function ChartCard({ title, description, children, footer, className }: { title: string; description?: string; children: ReactNode; footer?: ReactNode; className?: string }) {
  return (
    <Card className={cn("min-w-0", className)}>
      <CardHeader title={title} description={description} />
      <CardBody>{children}</CardBody>
      {footer && <div className="border-t border-border px-5 py-3 text-xs text-muted-foreground">{footer}</div>}
    </Card>
  );
}

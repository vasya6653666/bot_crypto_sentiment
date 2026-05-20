import type { ReactNode } from "react";
import { cn } from "@/app/components/ui/utils";

/** Строка «лейбл — значение» с моноширинным значением. Для модалок и блоков с метриками. */
export function SharedMetricRow({
  label,
  value,
  hint,
  valueClassName,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  valueClassName?: string;
}) {
  return (
    <div className="flex items-center justify-between gap-3 py-1.5 border-b border-border/40 last:border-0">
      <span className="text-sm text-muted-foreground">
        {label}
        {hint && <span className="ml-1 text-xs text-muted-foreground/70">({hint})</span>}
      </span>
      <span className={cn("text-sm font-mono", valueClassName)}>{value}</span>
    </div>
  );
}

import { cn } from "@/app/components/ui/utils";

type Risk = "LOW" | "MEDIUM" | "HIGH" | "EXTREME";

const styles: Record<Risk, string> = {
  LOW: "border-emerald-500/40 text-emerald-400",
  MEDIUM: "border-amber-500/40 text-amber-400",
  HIGH: "border-orange-500/40 text-orange-400",
  EXTREME: "border-red-500/50 text-red-400",
};

const labels: Record<Risk, string> = {
  LOW: "Низкий",
  MEDIUM: "Средний",
  HIGH: "Высокий",
  EXTREME: "Критический",
};

/** Бейдж уровня риска (используется в сигналах, сделках, истории). */
export function SharedRiskBadge({ risk, className }: { risk: Risk; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center px-2 py-0.5 rounded text-xs border",
        styles[risk],
        className,
      )}
    >
      ◉ {labels[risk]}
    </span>
  );
}

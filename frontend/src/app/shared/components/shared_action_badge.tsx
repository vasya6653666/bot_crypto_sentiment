import { cn } from "@/app/components/ui/utils";

type Action = "BUY" | "WATCH" | "SKIP";

const styles: Record<Action, string> = {
  BUY: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  WATCH: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  SKIP: "bg-zinc-500/10 text-zinc-300 border-zinc-500/30",
};

/** Цветной бейдж AI-действия. */
export function SharedActionBadge({ action, className }: { action: Action; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border",
        styles[action],
        className,
      )}
    >
      {action}
    </span>
  );
}

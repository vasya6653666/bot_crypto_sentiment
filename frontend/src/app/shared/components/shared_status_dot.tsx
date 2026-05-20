import { cn } from "@/app/components/ui/utils";

type Status = "online" | "offline" | "disabled" | "warning";

const styles: Record<Status, string> = {
  online: "bg-emerald-500",
  offline: "bg-red-500",
  disabled: "bg-zinc-500",
  warning: "bg-amber-500",
};

/** Цветная точка-индикатор статуса. Используется в источниках, топбаре, health-check. */
export function SharedStatusDot({
  status,
  pulsing = false,
  className,
}: {
  status: Status;
  pulsing?: boolean;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-block h-2 w-2 rounded-full",
        styles[status],
        pulsing && status === "online" && "animate-pulse",
        className,
      )}
    />
  );
}

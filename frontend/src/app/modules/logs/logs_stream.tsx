/**
 * Виртуализированная (нет, простая) лента логов с цветной подсветкой уровня.
 *
 * Раскраска: ERROR — красный, WARNING — янтарный, INFO — серый, DEBUG — приглушённый.
 * Сами строки — моноширинные, с фиксированным left-paddingом для аккуратного выравнивания.
 */
import { useMemo, useRef, useEffect } from "react";
import { Card, CardContent } from "@/app/components/ui/card";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import type { LogEntry } from "./logs_types";

const LEVEL_STYLE: Record<string, string> = {
  EMERG: "text-red-500",
  ALERT: "text-red-500",
  CRIT: "text-red-500",
  ERROR: "text-red-400",
  WARNING: "text-amber-400",
  NOTICE: "text-blue-400",
  INFO: "text-zinc-300",
  DEBUG: "text-zinc-500",
};

export function LogsStream({ items, autoScroll = true }: { items: LogEntry[]; autoScroll?: boolean }) {
  const containerRef = useRef<HTMLDivElement>(null);

  // Автоскролл к последней строке
  useEffect(() => {
    if (!autoScroll) return;
    const el = containerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [items, autoScroll]);

  const formatted = useMemo(
    () =>
      items.map((it) => ({
        ...it,
        time: new Date(it.timestamp).toLocaleTimeString("ru-RU", { hour12: false }),
      })),
    [items],
  );

  if (formatted.length === 0) {
    return (
      <SharedEmptyState
        title="Записей нет"
        description="Под текущие фильтры ничего не подошло. Расширьте период или измените уровень."
      />
    );
  }

  return (
    <Card>
      <CardContent className="p-0">
        <div
          ref={containerRef}
          className="font-mono text-xs leading-relaxed p-4 max-h-[60vh] overflow-y-auto bg-zinc-950/60"
        >
          {formatted.map((it, idx) => {
            const styleClass = LEVEL_STYLE[it.level] ?? "text-zinc-300";
            return (
              <div key={idx} className="flex gap-2 whitespace-pre-wrap break-words">
                <span className="text-muted-foreground shrink-0 w-[80px]">{it.time}</span>
                <span className={`shrink-0 w-[60px] ${styleClass}`}>{it.level}</span>
                <span className={styleClass}>{it.message}</span>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}

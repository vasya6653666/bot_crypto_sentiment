/**
 * Панель фильтров журналов: юнит (bot/api), уровень (info/warning/error), поиск, временное окно.
 */
import { Search } from "lucide-react";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/app/components/ui/select";
import type { LogPriority, LogUnit, LogsQuery } from "./logs_types";

const TIME_PRESETS: { label: string; value: string }[] = [
  { label: "5 минут", value: "5 minutes ago" },
  { label: "30 минут", value: "30 minutes ago" },
  { label: "1 час", value: "1 hour ago" },
  { label: "6 часов", value: "6 hours ago" },
  { label: "Сутки", value: "1 day ago" },
];

export function LogsFilters({
  query,
  onChange,
}: {
  query: LogsQuery;
  onChange: (next: LogsQuery) => void;
}) {
  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="flex flex-col">
        <label className="text-xs text-muted-foreground mb-1">Юнит</label>
        <Select
          value={query.unit ?? "bot"}
          onValueChange={(v) => onChange({ ...query, unit: v as LogUnit })}
        >
          <SelectTrigger className="w-[140px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="bot">Бот (crypto-bot)</SelectItem>
            <SelectItem value="api">API (crypto-api)</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="flex flex-col">
        <label className="text-xs text-muted-foreground mb-1">Уровень от</label>
        <Select
          value={query.priority ?? "info"}
          onValueChange={(v) => onChange({ ...query, priority: v as LogPriority })}
        >
          <SelectTrigger className="w-[140px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="debug">debug</SelectItem>
            <SelectItem value="info">info</SelectItem>
            <SelectItem value="warning">warning</SelectItem>
            <SelectItem value="error">error</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="flex flex-col">
        <label className="text-xs text-muted-foreground mb-1">Период</label>
        <Select
          value={query.since ?? "30 minutes ago"}
          onValueChange={(v) => onChange({ ...query, since: v })}
        >
          <SelectTrigger className="w-[160px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {TIME_PRESETS.map((p) => (
              <SelectItem key={p.value} value={p.value}>
                {p.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex-1 min-w-[220px]">
        <label className="text-xs text-muted-foreground mb-1 block">Поиск (regex)</label>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            value={query.q ?? ""}
            onChange={(e) => onChange({ ...query, q: e.target.value })}
            placeholder="Например: ROT|ERROR|BUY"
            className="pl-9"
          />
        </div>
      </div>

      <Button variant="outline" onClick={() => onChange({ unit: query.unit ?? "bot" })}>
        Сбросить
      </Button>
    </div>
  );
}

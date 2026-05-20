/**
 * Панель фильтров для таблицы сигналов: action, score range, risk, поиск по символу.
 */
import { Search } from "lucide-react";
import { Input } from "@/app/components/ui/input";
import { Slider } from "@/app/components/ui/slider";
import { ToggleGroup, ToggleGroupItem } from "@/app/components/ui/toggle-group";
import type { SignalsListFilter, SignalAction, SignalRiskLevel } from "./signals_types";

const ACTIONS: SignalAction[] = ["BUY", "WATCH", "SKIP"];
const RISKS: SignalRiskLevel[] = ["LOW", "MEDIUM", "HIGH", "EXTREME"];

interface Props {
  filter: SignalsListFilter;
  onChange: (next: SignalsListFilter) => void;
}

export function SignalsFilters({ filter, onChange }: Props) {
  return (
    <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:gap-6">
      <div className="relative flex-1 max-w-md">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          value={filter.q ?? ""}
          onChange={(e) => onChange({ ...filter, q: e.target.value || undefined, page: 1 })}
          placeholder="Поиск по символу или адресу"
          className="pl-9"
        />
      </div>

      <div className="space-y-2">
        <label className="text-xs uppercase tracking-wider text-muted-foreground">
          Действие
        </label>
        <ToggleGroup
          type="multiple"
          value={filter.action ?? []}
          onValueChange={(value) =>
            onChange({ ...filter, action: value as SignalAction[], page: 1 })
          }
        >
          {ACTIONS.map((a) => (
            <ToggleGroupItem key={a} value={a} className="h-8 px-3 text-xs">
              {a}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </div>

      <div className="space-y-2">
        <label className="text-xs uppercase tracking-wider text-muted-foreground">
          Риск
        </label>
        <ToggleGroup
          type="multiple"
          value={filter.risk ?? []}
          onValueChange={(value) =>
            onChange({ ...filter, risk: value as SignalRiskLevel[], page: 1 })
          }
        >
          {RISKS.map((r) => (
            <ToggleGroupItem key={r} value={r} className="h-8 px-3 text-xs">
              {r}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </div>

      <div className="space-y-2 min-w-[220px]">
        <label className="text-xs uppercase tracking-wider text-muted-foreground">
          Score: {(filter.scoreMin ?? 0).toFixed(2)}–{(filter.scoreMax ?? 1).toFixed(2)}
        </label>
        <Slider
          value={[(filter.scoreMin ?? 0) * 100, (filter.scoreMax ?? 1) * 100]}
          min={0}
          max={100}
          step={1}
          onValueChange={(value) =>
            onChange({
              ...filter,
              scoreMin: value[0] / 100,
              scoreMax: value[1] / 100,
              page: 1,
            })
          }
        />
      </div>
    </div>
  );
}

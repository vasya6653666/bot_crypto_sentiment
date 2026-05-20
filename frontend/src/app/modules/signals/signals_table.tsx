/**
 * Таблица AI-сигналов с раскрытием строки на reasoning + flags.
 */
import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/app/components/ui/table";
import { Button } from "@/app/components/ui/button";
import { SharedTokenBadge } from "@/app/shared/components/shared_token_badge";
import { SharedActionBadge } from "@/app/shared/components/shared_action_badge";
import { SharedRiskBadge } from "@/app/shared/components/shared_risk_badge";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import { formatDateTime } from "@/app/shared/format/format_time";
import { formatRatioAsPercent } from "@/app/shared/format/format_percent";
import { formatUsd } from "@/app/shared/format/format_currency";
import { cn } from "@/app/components/ui/utils";
import type { SignalSummary } from "./signals_types";

const decisionLabels: Record<string, string> = {
  BUY_EXECUTED: "Куплено",
  SKIP_BY_FILTER: "Отсечён фильтром",
  SKIP_BY_BUDGET: "Не хватило бюджета",
  SKIP_BY_COOLDOWN: "Cooldown",
  SKIP_BY_AI: "AI отказал",
};

interface Props {
  signals: SignalSummary[];
  onOpenDetail?: (id: string) => void;
}

export function SignalsTable({ signals, onOpenDetail }: Props) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  if (signals.length === 0) {
    return <SharedEmptyState title="Нет сигналов" description="Под условия фильтров ничего не подходит." />;
  }

  function toggle(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-8" />
            <TableHead>Время</TableHead>
            <TableHead>Токен</TableHead>
            <TableHead>Возраст</TableHead>
            <TableHead>Action</TableHead>
            <TableHead>Score</TableHead>
            <TableHead>Confidence</TableHead>
            <TableHead>Risk</TableHead>
            <TableHead>Scam</TableHead>
            <TableHead>Решение бота</TableHead>
            <TableHead className="text-right">P&L (если куплен)</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
        {signals.map((s) => {
          const isExpanded = expanded.has(s.id);
          return (
            <>
              <TableRow
                key={s.id}
                className="cursor-pointer hover:bg-muted/40"
                onClick={() => (onOpenDetail ? onOpenDetail(s.id) : toggle(s.id))}
              >
                <TableCell className="w-8">
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 w-6 p-0"
                    onClick={(e) => {
                      e.stopPropagation();
                      toggle(s.id);
                    }}
                  >
                    {isExpanded ? (
                      <ChevronDown className="h-4 w-4" />
                    ) : (
                      <ChevronRight className="h-4 w-4" />
                    )}
                  </Button>
                </TableCell>
                <TableCell className="text-xs">{formatDateTime(s.analyzedAt)}</TableCell>
                <TableCell>
                  <SharedTokenBadge symbol={s.tokenSymbol} address={s.tokenAddress} />
                </TableCell>
                <TableCell className="text-sm text-muted-foreground">
                  {s.tokenAgeMinutes.toFixed(0)} мин
                </TableCell>
                <TableCell>
                  <SharedActionBadge action={s.action} />
                </TableCell>
                <TableCell className="font-mono text-sm">{s.score.toFixed(2)}</TableCell>
                <TableCell className="font-mono text-sm">
                  {formatRatioAsPercent(s.confidence)}
                </TableCell>
                <TableCell>
                  <SharedRiskBadge risk={s.riskLevel} />
                </TableCell>
                <TableCell className="font-mono text-sm">
                  {formatRatioAsPercent(s.scamProbability)}
                </TableCell>
                <TableCell className="text-sm">
                  {decisionLabels[s.botDecision] ?? s.botDecision}
                </TableCell>
                <TableCell className="text-right font-mono">
                  {s.finalPnlUsd != null ? (
                    <span className={cn(s.finalPnlUsd >= 0 ? "text-emerald-400" : "text-red-400")}>
                      {formatUsd(s.finalPnlUsd, { sign: true })}
                    </span>
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                </TableCell>
              </TableRow>
              {isExpanded && (
                <TableRow key={`${s.id}-expand`} className="bg-muted/20">
                  <TableCell colSpan={11}>
                    <div className="p-3 space-y-2">
                      <p className="text-sm italic">«{s.reasoning}»</p>
                      {s.botDecisionReason && (
                        <p className="text-xs text-amber-400">
                          Причина решения бота: {s.botDecisionReason}
                        </p>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              )}
            </>
          );
        })}
        </TableBody>
      </Table>
    </div>
  );
}

/**
 * Таблица истории закрытых сделок.
 */
import { Eye } from "lucide-react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/app/components/ui/table";
import { Badge } from "@/app/components/ui/badge";
import { Button } from "@/app/components/ui/button";
import { SharedTokenBadge } from "@/app/shared/components/shared_token_badge";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import { formatTokenPrice, formatUsd } from "@/app/shared/format/format_currency";
import { formatDateTime, formatDuration } from "@/app/shared/format/format_time";
import { formatPercent } from "@/app/shared/format/format_percent";
import { cn } from "@/app/components/ui/utils";
import type { TradePosition } from "./trades_types";

const reasonLabels: Record<string, { label: string; variant: "default" | "destructive" | "secondary" }> = {
  closed_tp: { label: "TP", variant: "default" },
  closed_sl: { label: "SL", variant: "destructive" },
  closed_trailing: { label: "Trailing", variant: "secondary" },
  closed_manual: { label: "Ручное", variant: "secondary" },
  failed: { label: "Ошибка", variant: "destructive" },
};

interface Props {
  positions: TradePosition[];
  onOpenDetail?: (id: string) => void;
}

export function TradesHistoryTable({ positions, onOpenDetail }: Props) {
  if (positions.length === 0) {
    return <SharedEmptyState title="История пуста" description="Закрытых сделок пока нет." />;
  }

  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Токен</TableHead>
            <TableHead>Открыта</TableHead>
            <TableHead>Закрыта</TableHead>
            <TableHead>Длительность</TableHead>
            <TableHead>Вход</TableHead>
            <TableHead>Выход</TableHead>
            <TableHead>P&L</TableHead>
            <TableHead>Причина</TableHead>
            <TableHead className="text-right">Детали</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
        {positions.map((p) => {
          const isProfit = p.realizedPnlUsd >= 0;
          const reason = reasonLabels[p.status] ?? { label: p.exitReason ?? "—", variant: "secondary" as const };
          return (
            <TableRow key={p.id} className={cn(isProfit ? "bg-emerald-500/5" : "bg-red-500/5")}>
              <TableCell>
                <SharedTokenBadge symbol={p.tokenSymbol} address={p.tokenAddress} />
              </TableCell>
              <TableCell className="text-sm">{formatDateTime(p.openedAt)}</TableCell>
              <TableCell className="text-sm">
                {p.closedAt ? formatDateTime(p.closedAt) : "—"}
              </TableCell>
              <TableCell>{p.closedAt ? formatDuration(p.openedAt, p.closedAt) : "—"}</TableCell>
              <TableCell className="font-mono text-sm">{formatTokenPrice(p.entryPriceUsd)}</TableCell>
              <TableCell className="font-mono text-sm">
                {p.exitPriceUsd ? formatTokenPrice(p.exitPriceUsd) : "—"}
              </TableCell>
              <TableCell>
                <div className={cn("font-mono font-semibold", isProfit ? "text-emerald-400" : "text-red-400")}>
                  {formatUsd(p.realizedPnlUsd, { sign: true })}{" "}
                  <span className="text-xs">{formatPercent(p.pnlPercent)}</span>
                </div>
              </TableCell>
              <TableCell>
                <Badge variant={reason.variant}>{reason.label}</Badge>
              </TableCell>
              <TableCell className="text-right">
                {onOpenDetail && (
                  <Button variant="ghost" size="sm" onClick={() => onOpenDetail(p.id)}>
                    <Eye className="h-4 w-4" />
                  </Button>
                )}
              </TableCell>
            </TableRow>
          );
        })}
        </TableBody>
      </Table>
    </div>
  );
}

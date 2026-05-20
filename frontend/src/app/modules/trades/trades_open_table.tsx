/**
 * Таблица открытых позиций. Используется и на дашборде (compact),
 * и на полной странице сделок (full).
 */
import { Eye, X } from "lucide-react";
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
import { formatUsd, formatTokenPrice } from "@/app/shared/format/format_currency";
import { formatDuration } from "@/app/shared/format/format_time";
import { formatPercent } from "@/app/shared/format/format_percent";
import { cn } from "@/app/components/ui/utils";
import type { TradePosition } from "./trades_types";

interface Props {
  positions: TradePosition[];
  variant?: "compact" | "full";
  onOpenDetail?: (id: string) => void;
  onClose?: (id: string) => void;
}

export function TradesOpenTable({ positions, variant = "full", onOpenDetail, onClose }: Props) {
  if (positions.length === 0) {
    return (
      <SharedEmptyState
        title="Нет открытых позиций"
        description="Бот сканирует рынок и сообщит о входе через Telegram."
      />
    );
  }

  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Токен</TableHead>
            <TableHead>Возраст</TableHead>
            <TableHead>Вход</TableHead>
            <TableHead>Текущая</TableHead>
            {variant === "full" && <TableHead>Максимум</TableHead>}
            <TableHead>P&L</TableHead>
            {variant === "full" && <TableHead>Просадка от пика</TableHead>}
            {variant === "full" && <TableHead>Объём</TableHead>}
            <TableHead>Статус</TableHead>
            <TableHead className="text-right">Действия</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
        {positions.map((p) => {
          const isProfit = p.pnlPercent >= 0;
          const totalPnl = p.realizedPnlUsd + p.unrealizedPnlUsd;
          return (
            <TableRow
              key={p.id}
              className={cn(isProfit ? "bg-emerald-500/5" : "bg-red-500/5")}
            >
              <TableCell>
                <SharedTokenBadge symbol={p.tokenSymbol} address={p.tokenAddress} />
              </TableCell>
              <TableCell className="text-muted-foreground">
                {formatDuration(p.openedAt)}
              </TableCell>
              <TableCell className="font-mono text-sm">
                {formatTokenPrice(p.entryPriceUsd)}
              </TableCell>
              <TableCell className="font-mono text-sm">
                {formatTokenPrice(p.currentPriceUsd)}
              </TableCell>
              {variant === "full" && (
                <TableCell className="font-mono text-sm">
                  {formatTokenPrice(p.highestPriceUsd)}
                </TableCell>
              )}
              <TableCell>
                <div
                  className={cn(
                    "font-mono font-semibold",
                    isProfit ? "text-emerald-400" : "text-red-400",
                  )}
                >
                  {formatUsd(totalPnl, { sign: true })}{" "}
                  <span className="text-xs">{formatPercent(p.pnlPercent)}</span>
                </div>
              </TableCell>
              {variant === "full" && (
                <TableCell className="text-sm text-muted-foreground">
                  {formatPercent(p.drawdownFromPeakPercent)}
                </TableCell>
              )}
              {variant === "full" && (
                <TableCell className="font-mono text-sm">
                  {formatUsd(p.entryAmountUsd)}
                </TableCell>
              )}
              <TableCell>
                <Badge variant={p.partialTpTaken ? "default" : "secondary"}>
                  {p.partialTpTaken ? "Частичный TP" : "HOLD"}
                </Badge>
              </TableCell>
              <TableCell className="text-right">
                <div className="flex items-center justify-end gap-1">
                  {onOpenDetail && (
                    <Button variant="ghost" size="sm" onClick={() => onOpenDetail(p.id)}>
                      <Eye className="h-4 w-4" />
                    </Button>
                  )}
                  {onClose && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onClose(p.id)}
                      className="text-red-500 hover:text-red-600"
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              </TableCell>
            </TableRow>
          );
        })}
        </TableBody>
      </Table>
    </div>
  );
}

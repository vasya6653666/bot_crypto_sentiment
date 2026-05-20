/**
 * Модалка деталей сделки: шапка с токеном, метрики, история событий, AI-анализ.
 */
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/app/components/ui/dialog";
import { Badge } from "@/app/components/ui/badge";
import { SharedMetricRow } from "@/app/shared/components/shared_metric_row";
import { SharedRiskBadge } from "@/app/shared/components/shared_risk_badge";
import { SharedTokenBadge } from "@/app/shared/components/shared_token_badge";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { tradesApi } from "./trades_api";
import { formatTokenPrice, formatUsd } from "@/app/shared/format/format_currency";
import { formatDateTime, formatDuration } from "@/app/shared/format/format_time";
import { formatPercent, formatRatioAsPercent } from "@/app/shared/format/format_percent";
import { ExternalLink } from "lucide-react";
import { cn } from "@/app/components/ui/utils";
import type { TradeEvent } from "./trades_types";

const eventLabels: Record<TradeEvent["type"], string> = {
  entry: "Вход в позицию",
  partial_tp: "Частичный TP",
  take_profit: "Полный TP",
  stop_loss: "Стоп-лосс",
  trailing_stop: "Trailing-стоп",
  manual_close: "Ручное закрытие",
  price_update: "Обновление цены",
};

interface Props {
  positionId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function TradesDetailModal({ positionId, open, onOpenChange }: Props) {
  const { data, loading, error, refresh } = useAsync(
    () => (positionId ? tradesApi.detail(positionId) : Promise.resolve(null)),
    [positionId],
    { enabled: open && Boolean(positionId) },
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-3xl max-h-[85vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>Детали сделки</DialogTitle>
          <DialogDescription>Метрики, события, AI-анализ на момент входа</DialogDescription>
        </DialogHeader>

        {/* Нативный скролл вместо Radix ScrollArea — стабильнее в модалках */}
        <div className="flex-1 min-h-0 overflow-y-auto pr-2">
          <div>
            {loading && <SharedLoadingRows rows={6} />}
            {error && <SharedErrorState message={error.message} onRetry={refresh} />}
            {data && (
              <div className="space-y-6">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <SharedTokenBadge
                    symbol={data.position.tokenSymbol}
                    address={data.position.tokenAddress}
                  />
                  <Badge variant="outline">
                    {data.position.status === "open" ? "Открыта" : "Закрыта"}
                  </Badge>
                </div>

                <section className="space-y-1">
                  <SharedMetricRow
                    label="Открыта"
                    value={formatDateTime(data.position.openedAt)}
                  />
                  {data.position.closedAt && (
                    <SharedMetricRow
                      label="Закрыта"
                      value={`${formatDateTime(data.position.closedAt)} (${formatDuration(
                        data.position.openedAt,
                        data.position.closedAt,
                      )})`}
                    />
                  )}
                  <SharedMetricRow
                    label="Цена входа"
                    value={formatTokenPrice(data.position.entryPriceUsd)}
                  />
                  <SharedMetricRow
                    label="Текущая цена"
                    value={formatTokenPrice(data.position.currentPriceUsd)}
                  />
                  <SharedMetricRow
                    label="Максимум цены"
                    value={formatTokenPrice(data.position.highestPriceUsd)}
                  />
                  <SharedMetricRow
                    label="Объём входа"
                    value={formatUsd(data.position.entryAmountUsd)}
                  />
                  <SharedMetricRow
                    label="Реализованный P&L"
                    value={formatUsd(data.position.realizedPnlUsd, { sign: true })}
                    valueClassName={cn(
                      data.position.realizedPnlUsd >= 0 ? "text-emerald-400" : "text-red-400",
                    )}
                  />
                  <SharedMetricRow
                    label="Нереализованный P&L"
                    value={formatUsd(data.position.unrealizedPnlUsd, { sign: true })}
                  />
                  <SharedMetricRow
                    label="P&L %"
                    value={formatPercent(data.position.pnlPercent)}
                    valueClassName={cn(
                      data.position.pnlPercent >= 0 ? "text-emerald-400" : "text-red-400",
                    )}
                  />
                  <SharedMetricRow
                    label="Просадка от пика"
                    value={formatPercent(data.position.drawdownFromPeakPercent)}
                  />
                  <SharedMetricRow
                    label="Частичный TP взят"
                    value={data.position.partialTpTaken ? "Да" : "Нет"}
                  />
                  <SharedMetricRow
                    label="Режим"
                    value={data.position.isDryRun ? "DRY RUN" : "LIVE"}
                  />
                </section>

                {data.signal && (
                  <section className="space-y-3">
                    <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wider">
                      AI-анализ при входе
                    </h3>
                    <div className="space-y-1">
                      <SharedMetricRow label="Score" value={data.signal.score.toFixed(2)} />
                      <SharedMetricRow
                        label="Confidence"
                        value={formatRatioAsPercent(data.signal.confidence)}
                      />
                      <SharedMetricRow
                        label="Scam probability"
                        value={formatRatioAsPercent(data.signal.scamProbability)}
                      />
                      <SharedMetricRow
                        label="Risk"
                        value={
                          <SharedRiskBadge
                            risk={data.signal.riskLevel as "LOW" | "MEDIUM" | "HIGH" | "EXTREME"}
                          />
                        }
                      />
                    </div>
                    <p className="text-sm italic text-muted-foreground">
                      «{data.signal.reasoning}»
                    </p>

                    {data.signal.greenFlags.length > 0 && (
                      <div>
                        <p className="text-xs uppercase tracking-wider text-emerald-500 mb-1">
                          Плюсы
                        </p>
                        <ul className="text-sm space-y-1">
                          {data.signal.greenFlags.map((g, i) => (
                            <li key={i}>＋ {g}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {data.signal.redFlags.length > 0 && (
                      <div>
                        <p className="text-xs uppercase tracking-wider text-red-500 mb-1">
                          Минусы
                        </p>
                        <ul className="text-sm space-y-1">
                          {data.signal.redFlags.map((r, i) => (
                            <li key={i}>－ {r}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </section>
                )}

                <section className="space-y-2">
                  <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wider">
                    События
                  </h3>
                  {data.events.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Событий пока нет.</p>
                  ) : (
                    <ul className="space-y-2">
                      {data.events.map((ev) => (
                        <li
                          key={ev.id}
                          className="flex items-start justify-between gap-3 p-3 rounded border border-border/60 bg-card/40"
                        >
                          <div className="space-y-1">
                            <div className="text-sm font-medium">{eventLabels[ev.type]}</div>
                            <div className="text-xs text-muted-foreground">
                              {formatDateTime(ev.createdAt)}
                            </div>
                            {ev.amountUsd != null && (
                              <div className="text-xs">
                                Сумма: {formatUsd(ev.amountUsd, { sign: true })}
                              </div>
                            )}
                          </div>
                          <div className="text-right">
                            <div className="font-mono text-sm">{formatTokenPrice(ev.priceUsd)}</div>
                            {ev.txSignature && (
                              <a
                                href={`https://solscan.io/tx/${ev.txSignature}`}
                                target="_blank"
                                rel="noreferrer"
                                className="text-xs text-muted-foreground inline-flex items-center gap-1 hover:text-foreground"
                              >
                                tx <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              </div>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

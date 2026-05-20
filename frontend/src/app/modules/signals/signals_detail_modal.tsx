/**
 * Модалка деталей сигнала: метрики, флаги, сырой ответ Claude.
 */
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/app/components/ui/dialog";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { signalsApi } from "./signals_api";
import { SharedTokenBadge } from "@/app/shared/components/shared_token_badge";
import { SharedActionBadge } from "@/app/shared/components/shared_action_badge";
import { SharedRiskBadge } from "@/app/shared/components/shared_risk_badge";
import { SharedMetricRow } from "@/app/shared/components/shared_metric_row";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { formatUsd } from "@/app/shared/format/format_currency";
import { formatPercent, formatRatioAsPercent } from "@/app/shared/format/format_percent";
import { formatDateTime } from "@/app/shared/format/format_time";

interface Props {
  signalId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function SignalsDetailModal({ signalId, open, onOpenChange }: Props) {
  const { data, loading, error, refresh } = useAsync(
    () => (signalId ? signalsApi.detail(signalId) : Promise.resolve(null)),
    [signalId],
    { enabled: open && Boolean(signalId) },
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-3xl max-h-[85vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>AI-анализ токена</DialogTitle>
        </DialogHeader>
        {/*
          Простой нативный скролл — без Radix ScrollArea.
          Radix ScrollArea прячет родной скроллбар и показывает свой только при
          ховере, а в модалке это сбивает с толку. Используем обычный
          overflow-y-auto: всегда видно где находишься, работает с колесом
          и тачем без накладок.
        */}
        <div className="flex-1 min-h-0 overflow-y-auto pr-2">
          {loading && <SharedLoadingRows rows={5} />}
          {error && <SharedErrorState message={error.message} onRetry={refresh} />}
          {data && (
            <div className="space-y-5">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <SharedTokenBadge symbol={data.tokenSymbol} address={data.tokenAddress} />
                <div className="flex items-center gap-2">
                  <SharedActionBadge action={data.action} />
                  <SharedRiskBadge risk={data.riskLevel} />
                </div>
              </div>

              <section className="space-y-1">
                <SharedMetricRow label="Время анализа" value={formatDateTime(data.analyzedAt)} />
                <SharedMetricRow
                  label="Возраст токена"
                  value={`${data.tokenAgeMinutes.toFixed(1)} мин`}
                />
                <SharedMetricRow label="Score" value={data.score.toFixed(3)} />
                <SharedMetricRow
                  label="Confidence"
                  value={formatRatioAsPercent(data.confidence)}
                />
                <SharedMetricRow
                  label="Scam probability"
                  value={formatRatioAsPercent(data.scamProbability)}
                />
              </section>

              <section className="space-y-2">
                <h4 className="text-xs uppercase tracking-wider text-muted-foreground">
                  Метрики токена (отправлены в Claude)
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-x-4">
                  <SharedMetricRow
                    label="Ликвидность"
                    value={formatUsd(data.snapshot.liquidityUsd)}
                  />
                  <SharedMetricRow
                    label="Volume 5m"
                    value={formatUsd(data.snapshot.volume5mUsd)}
                  />
                  <SharedMetricRow
                    label="Volume 1h"
                    value={formatUsd(data.snapshot.volume1hUsd)}
                  />
                  <SharedMetricRow
                    label="Volume 24h"
                    value={formatUsd(data.snapshot.volume24hUsd)}
                  />
                  <SharedMetricRow
                    label="Buys 24h / Sells 24h"
                    value={`${data.snapshot.txns24hBuys} / ${data.snapshot.txns24hSells}`}
                  />
                  <SharedMetricRow
                    label="Buy/Sell 24h"
                    value={data.snapshot.buySellRatio24h.toFixed(2)}
                  />
                  <SharedMetricRow
                    label="Δ цены 5m"
                    value={formatPercent(data.snapshot.priceChange5m)}
                  />
                  <SharedMetricRow
                    label="Δ цены 24h"
                    value={formatPercent(data.snapshot.priceChange24h)}
                  />
                </div>
              </section>

              <section className="space-y-2">
                <p className="text-sm italic">«{data.reasoning}»</p>
                {data.greenFlags.length > 0 && (
                  <div>
                    <p className="text-xs uppercase tracking-wider text-emerald-500 mb-1">Плюсы</p>
                    <ul className="text-sm space-y-1">
                      {data.greenFlags.map((g, i) => (
                        <li key={i}>＋ {g}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {data.redFlags.length > 0 && (
                  <div>
                    <p className="text-xs uppercase tracking-wider text-red-500 mb-1">Минусы</p>
                    <ul className="text-sm space-y-1">
                      {data.redFlags.map((g, i) => (
                        <li key={i}>－ {g}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>

              <details className="text-xs">
                <summary className="cursor-pointer text-muted-foreground">
                  Сырой JSON Claude
                </summary>
                <pre className="mt-2 p-3 bg-background/60 rounded overflow-x-auto">
                  {JSON.stringify(data.rawResponse, null, 2)}
                </pre>
              </details>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}

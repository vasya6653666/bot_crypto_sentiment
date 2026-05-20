/**
 * Главная страница: KPI, активные позиции, лента сигналов, графики, статус источников.
 * Все данные грузятся через dashboard_api. Реалтайм-обновление через ws-канал bot/trades/signals.
 */
import { useCallback } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Button } from "@/app/components/ui/button";
import {
  Tooltip as RTooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  BarChart,
  Bar,
} from "recharts";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { useRealtime } from "@/app/shared/hooks/shared_use_realtime";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingCards, SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import { SharedTokenBadge } from "@/app/shared/components/shared_token_badge";
import { SharedActionBadge } from "@/app/shared/components/shared_action_badge";
import { SharedRiskBadge } from "@/app/shared/components/shared_risk_badge";
import { SharedStatusDot } from "@/app/shared/components/shared_status_dot";
import { formatUsd, formatTokenPrice } from "@/app/shared/format/format_currency";
import { formatPercent, formatRatioAsPercent } from "@/app/shared/format/format_percent";
import { formatTimeAgo, formatDuration } from "@/app/shared/format/format_time";
import { dashboardApi } from "./dashboard_api";
import type { DashboardSourceStatus } from "./dashboard_types";

const SOURCE_LABELS: Record<string, string> = {
  dexscreener: "DexScreener",
  pumpfun: "Pump.fun",
  telegram_parser: "Telegram-парсер",
  reddit: "Reddit",
  ai_proxy: "AI-прокси",
  solana_rpc: "Solana RPC",
};

export function DashboardView() {
  const kpi = useAsync(() => dashboardApi.getKpi(), [], { pollIntervalMs: 30_000 });
  const activeTrades = useAsync(() => dashboardApi.getActiveTrades(10), [], { pollIntervalMs: 15_000 });
  const recentSignals = useAsync(() => dashboardApi.getRecentSignals(8), [], { pollIntervalMs: 15_000 });
  const pnlSeries = useAsync(() => dashboardApi.getPnlSeries("24h"), [], { pollIntervalMs: 60_000 });
  const distribution = useAsync(() => dashboardApi.getActionDistribution("24h"), [], { pollIntervalMs: 60_000 });
  const sources = useAsync(() => dashboardApi.getSourcesStatus(), [], { pollIntervalMs: 30_000 });

  // Реалтайм: события из бота → инвалидация
  useRealtime(
    "trades",
    useCallback(() => {
      void activeTrades.refresh();
      void kpi.refresh();
      void pnlSeries.refresh();
    }, [activeTrades, kpi, pnlSeries]),
  );
  useRealtime(
    "signals",
    useCallback(() => {
      void recentSignals.refresh();
      void distribution.refresh();
    }, [recentSignals, distribution]),
  );

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="Дашборд"
        description="Сводка состояния бота и торговых результатов"
      />

      {/* KPI */}
      {kpi.loading && !kpi.data ? (
        <SharedLoadingCards />
      ) : kpi.error ? (
        <SharedErrorState message={kpi.error.message} onRetry={kpi.refresh} />
      ) : kpi.data ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard
            title="Общий P&L"
            value={formatUsd(kpi.data.totalPnlUsd, { sign: true })}
            sub={`за 24ч: ${formatUsd(kpi.data.totalPnlChange24hUsd, { sign: true })}`}
            positive={kpi.data.totalPnlUsd >= 0}
          />
          <KpiCard
            title="Win-rate"
            value={`${kpi.data.winRatePercent.toFixed(1)}%`}
            sub={`по последним ${kpi.data.winRateWindowSize}`}
          />
          <KpiCard
            title="Открытые позиции"
            value={`${kpi.data.openPositions} / ${kpi.data.maxConcurrentPositions}`}
            sub="используется / лимит"
          />
          <KpiCard
            title="Бюджет"
            value={formatUsd(kpi.data.usedBudgetUsd)}
            sub={`из ${formatUsd(kpi.data.totalBudgetUsd)}`}
          />
        </div>
      ) : null}

      {/* Активные позиции */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Открытые позиции</CardTitle>
          {(activeTrades.data?.length ?? 0) > 0 && (
            <Button variant="ghost" size="sm" onClick={() => location.assign("#trades")}>
              Все сделки →
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {activeTrades.loading && !activeTrades.data ? (
            <SharedLoadingRows />
          ) : activeTrades.error ? (
            <SharedErrorState message={activeTrades.error.message} onRetry={activeTrades.refresh} />
          ) : (activeTrades.data?.length ?? 0) === 0 ? (
            <SharedEmptyState
              title="Нет открытых позиций"
              description="Бот сканирует рынок. Когда найдёт подходящий токен — позиция появится здесь."
            />
          ) : (
            <div className="space-y-2">
              {activeTrades.data!.map((p) => {
                const profitable = p.pnlUsd >= 0;
                return (
                  <div
                    key={p.id}
                    className={`grid grid-cols-12 items-center gap-3 px-3 py-2 rounded border ${
                      profitable ? "border-emerald-500/20 bg-emerald-500/5" : "border-red-500/20 bg-red-500/5"
                    }`}
                  >
                    <div className="col-span-3">
                      <SharedTokenBadge symbol={p.tokenSymbol} address={p.tokenAddress} />
                    </div>
                    <div className="col-span-2 text-sm font-mono">
                      {formatTokenPrice(p.entryPriceUsd)}
                    </div>
                    <div className="col-span-2 text-sm font-mono">
                      {formatTokenPrice(p.currentPriceUsd)}
                    </div>
                    <div className="col-span-3 text-sm font-mono">
                      <span className={profitable ? "text-emerald-400" : "text-red-400"}>
                        {formatUsd(p.pnlUsd, { sign: true })} ({formatPercent(p.pnlPercent)})
                      </span>
                    </div>
                    <div className="col-span-2 text-xs text-muted-foreground">
                      {formatDuration(p.openedAt)}
                      {p.partialTpTaken && (
                        <span className="ml-2 text-emerald-400">• частичный TP</span>
                      )}
                      {p.isDryRun && <span className="ml-2 text-amber-400">• DRY</span>}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Лента сигналов */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Последние AI-сигналы</CardTitle>
          {(recentSignals.data?.length ?? 0) > 0 && (
            <Button variant="ghost" size="sm" onClick={() => location.assign("#signals")}>
              Все сигналы →
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {recentSignals.loading && !recentSignals.data ? (
            <SharedLoadingRows />
          ) : recentSignals.error ? (
            <SharedErrorState message={recentSignals.error.message} onRetry={recentSignals.refresh} />
          ) : (recentSignals.data?.length ?? 0) === 0 ? (
            <SharedEmptyState
              title="Сигналов пока нет"
              description="Как только бот проанализирует первый токен — он появится здесь."
            />
          ) : (
            <div className="space-y-3">
              {recentSignals.data!.map((s) => {
                const executed = s.botDecision === "BUY_EXECUTED";
                return (
                  <div
                    key={s.id}
                    className={`border-l-4 rounded p-3 ${
                      executed
                        ? "border-emerald-500/60 bg-emerald-500/5"
                        : s.action === "WATCH"
                          ? "border-blue-500/40 bg-blue-500/5"
                          : "border-zinc-600/40 bg-zinc-500/5"
                    }`}
                  >
                    <div className="flex items-center gap-3 mb-2 flex-wrap">
                      <span className="text-base">
                        {executed ? "⚡" : s.action === "WATCH" ? "⊙" : "▢"}
                      </span>
                      <span className="text-xs font-medium uppercase text-muted-foreground">
                        {executed ? "Сигнал" : s.action === "WATCH" ? "AI видит потенциал" : "Пропущен"}
                      </span>
                      <SharedTokenBadge symbol={s.tokenSymbol} address={s.tokenAddress} />
                      <SharedActionBadge action={s.action} />
                      <SharedRiskBadge risk={s.riskLevel} />
                      <span className="text-xs font-mono ml-auto">
                        score <span className="text-emerald-400">{s.score.toFixed(2)}</span> /
                        conf <span className="text-blue-400 ml-1">{formatRatioAsPercent(s.confidence)}</span> /
                        scam <span className="text-red-400 ml-1">{formatRatioAsPercent(s.scamProbability)}</span>
                      </span>
                    </div>
                    <p className="text-sm text-muted-foreground italic line-clamp-2">"{s.reasoning}"</p>
                    <div className="flex items-center justify-between mt-2">
                      <span className="text-xs text-muted-foreground">{formatTimeAgo(s.analyzedAt)}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Графики */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">P&L кумулятивный (24ч)</CardTitle>
          </CardHeader>
          <CardContent>
            {pnlSeries.loading && !pnlSeries.data ? (
              <SharedLoadingRows rows={2} />
            ) : pnlSeries.data && pnlSeries.data.length > 0 ? (
              <ResponsiveContainer width="100%" height={250}>
                <LineChart data={pnlSeries.data}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2A2A35" />
                  <XAxis dataKey="time" stroke="#9B9BA8" style={{ fontSize: 12 }} />
                  <YAxis
                    stroke="#9B9BA8"
                    style={{ fontSize: 12 }}
                    tickFormatter={(v: number) => `$${v}`}
                  />
                  <RTooltip
                    contentStyle={{
                      backgroundColor: "#1C1C24",
                      border: "1px solid #2A2A35",
                      borderRadius: "6px",
                    }}
                    labelStyle={{ color: "#ECECF1" }}
                    formatter={(v: number) => [`$${v.toFixed(2)}`, "P&L"]}
                  />
                  <Line
                    type="monotone"
                    dataKey="pnlUsd"
                    stroke="#10B981"
                    strokeWidth={2}
                    dot={{ fill: "#10B981", r: 4 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <SharedEmptyState
                title="Нет данных"
                description="Закрытых сделок за сутки ещё не было."
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Распределение AI-решений (24ч)</CardTitle>
          </CardHeader>
          <CardContent>
            {distribution.loading && !distribution.data ? (
              <SharedLoadingRows rows={2} />
            ) : distribution.data && distribution.data.some((d) => d.count > 0) ? (
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={distribution.data} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#2A2A35" />
                  <XAxis type="number" stroke="#9B9BA8" style={{ fontSize: 12 }} />
                  <YAxis
                    type="category"
                    dataKey="action"
                    stroke="#9B9BA8"
                    style={{ fontSize: 12 }}
                    width={70}
                  />
                  <RTooltip
                    contentStyle={{
                      backgroundColor: "#1C1C24",
                      border: "1px solid #2A2A35",
                      borderRadius: "6px",
                    }}
                    formatter={(v: number, _n, props: any) => [
                      `${v} (${props.payload.percentage}%)`,
                      "Количество",
                    ]}
                  />
                  <Bar dataKey="count" fill="#6366F1" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <SharedEmptyState
                title="Сигналов за период нет"
                description="Бот ещё не успел проанализировать ни одного токена за выбранный период."
              />
            )}
          </CardContent>
        </Card>
      </div>

      {/* Источники */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Источники данных</CardTitle>
        </CardHeader>
        <CardContent>
          {sources.loading && !sources.data ? (
            <SharedLoadingRows rows={3} />
          ) : sources.error ? (
            <SharedErrorState message={sources.error.message} onRetry={sources.refresh} />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {(sources.data ?? []).map((s) => (
                <SourceRow key={s.name} source={s} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function KpiCard({
  title,
  value,
  sub,
  positive,
}: {
  title: string;
  value: string;
  sub?: string;
  positive?: boolean;
}) {
  return (
    <Card>
      <CardContent className="p-6 space-y-1">
        <p className="text-sm text-muted-foreground">{title}</p>
        <p
          className={`text-3xl font-mono font-bold ${
            positive === undefined ? "" : positive ? "text-emerald-400" : "text-red-400"
          }`}
        >
          {value}
        </p>
        {sub && <p className="text-xs text-muted-foreground">{sub}</p>}
      </CardContent>
    </Card>
  );
}

function SourceRow({ source }: { source: DashboardSourceStatus }) {
  const status =
    source.status === "online"
      ? "online"
      : source.status === "disabled"
        ? "disabled"
        : "offline";
  const label = SOURCE_LABELS[source.name] ?? source.name;
  return (
    <div className="flex items-center justify-between py-2 px-3 rounded border border-border/40">
      <div className="flex items-center gap-2">
        <SharedStatusDot status={status} pulsing={status === "online"} />
        <span className="text-sm">{label}</span>
      </div>
      <span className="text-xs text-muted-foreground font-mono truncate max-w-[180px]" title={source.metric}>
        {source.metric}
      </span>
    </div>
  );
}

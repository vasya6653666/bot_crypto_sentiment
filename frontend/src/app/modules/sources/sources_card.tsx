/**
 * Карточка одного источника на экране Sources.
 */
import { useCallback } from "react";
import { Activity, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/app/components/ui/card";
import { Button } from "@/app/components/ui/button";
import { Badge } from "@/app/components/ui/badge";
import { SharedStatusDot } from "@/app/shared/components/shared_status_dot";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { formatTimeAgo } from "@/app/shared/format/format_time";
import { sourcesApi } from "./sources_api";
import type { SourceItem } from "./sources_types";

const LABELS: Record<string, string> = {
  dexscreener: "DexScreener",
  pumpfun: "Pump.fun",
  telegram_parser: "Telegram-парсер",
  reddit: "Reddit",
  ai_proxy: "AI-прокси",
  solana_rpc: "Solana RPC",
};

const DESCRIPTIONS: Record<string, string> = {
  dexscreener: "Поиск свежих токенов на Solana и обновление цен",
  pumpfun: "Альтернативный источник запусков (Cloudflare режет — часто отключён)",
  telegram_parser: "Чтение сигналов из Telegram-каналов через Telethon",
  reddit: "Парсинг сабреддитов на упоминания токенов",
  ai_proxy: "Прокси к Claude для анализа токенов",
  solana_rpc: "RPC-эндпоинт для on-chain операций",
};

export function SourcesCard({
  source,
  onChanged,
}: {
  source: SourceItem;
  onChanged: () => void;
}) {
  const pings = useAsync(
    () => sourcesApi.pings(source.name, 60, 30),
    [source.name],
    { enabled: source.enabled, pollIntervalMs: 60_000 },
  );

  const handleProbe = useCallback(async () => {
    try {
      const res = await sourcesApi.probe(source.name);
      if (res.isOk) {
        toast.success(`Проба ${LABELS[source.name] ?? source.name}: OK (${res.latencyMs} мс)`);
      } else {
        toast.error(`Проба не прошла: ${res.errorMessage ?? "ошибка"}`);
      }
      onChanged();
      void pings.refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Ошибка пробы");
    }
  }, [source.name, onChanged, pings]);

  const status =
    source.status === "online"
      ? "online"
      : source.status === "disabled"
        ? "disabled"
        : source.status === "offline"
          ? "offline"
          : "warning";

  return (
    <Card>
      <CardContent className="p-4 space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <SharedStatusDot status={status} pulsing={status === "online"} />
              <h3 className="font-semibold">{LABELS[source.name] ?? source.name}</h3>
              {!source.enabled && <Badge variant="secondary">Выключен</Badge>}
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              {DESCRIPTIONS[source.name] ?? "Источник данных"}
            </p>
          </div>
          <Button size="sm" variant="outline" onClick={handleProbe} disabled={!source.enabled}>
            <RefreshCw className="h-3.5 w-3.5 mr-2" />
            Пробить
          </Button>
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="space-y-0.5">
            <div className="text-muted-foreground">Последний OK</div>
            <div className="font-mono">
              {source.lastOkAt ? formatTimeAgo(source.lastOkAt) : "—"}
            </div>
          </div>
          <div className="space-y-0.5">
            <div className="text-muted-foreground">Латентность</div>
            <div className="font-mono">
              {source.lastLatencyMs !== null ? `${source.lastLatencyMs} мс` : "—"}
            </div>
          </div>
          <div className="space-y-0.5">
            <div className="text-muted-foreground">Успешность 15м</div>
            <div className="font-mono">
              {source.successRate15m !== null
                ? `${(source.successRate15m * 100).toFixed(0)}% (${source.pingsTotal15m - source.pingsFailed15m}/${source.pingsTotal15m})`
                : "нет данных"}
            </div>
          </div>
          <div className="space-y-0.5">
            <div className="text-muted-foreground">Последняя ошибка</div>
            <div className="font-mono truncate" title={source.lastError ?? ""}>
              {source.lastError ? formatTimeAgo(source.lastErrorAt ?? "") : "—"}
            </div>
          </div>
        </div>

        {source.lastError && (
          <div className="text-xs px-2 py-1.5 rounded bg-red-500/10 text-red-400 border border-red-500/20">
            {source.lastError}
          </div>
        )}

        {/* Sparkline-полоска: ok/error за последние 30 пингов */}
        {pings.data && pings.data.items.length > 0 && (
          <div>
            <div className="text-xs text-muted-foreground mb-1 flex items-center gap-1">
              <Activity className="h-3 w-3" />
              Последние пинги (новее → старше)
            </div>
            <div className="flex gap-0.5 h-3">
              {pings.data.items.slice(0, 30).map((p, i) => (
                <div
                  key={i}
                  className={`flex-1 rounded-sm ${p.isOk ? "bg-emerald-500/70" : "bg-red-500/70"}`}
                  title={`${p.timestamp} • ${p.isOk ? "OK" : "FAIL"}${p.latencyMs ? ` • ${p.latencyMs} мс` : ""}${p.errorMessage ? ` • ${p.errorMessage}` : ""}`}
                />
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

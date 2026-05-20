/**
 * Полный экран «Логи системы».
 * Поллим API каждые 5 секунд (как «псевдо-стрим»), пока не подключим WebSocket logs.stream.
 */
import { useState } from "react";
import { Download, Pause, Play } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/app/components/ui/card";
import { Button } from "@/app/components/ui/button";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { useDebounce } from "@/app/shared/hooks/shared_use_debounce";
import { logsApi } from "./logs_api";
import { LogsFilters } from "./logs_filters";
import { LogsStream } from "./logs_stream";
import type { LogsQuery } from "./logs_types";

export function LogsView() {
  const [query, setQuery] = useState<LogsQuery>({
    unit: "bot",
    priority: "info",
    since: "30 minutes ago",
    limit: 500,
  });
  const [paused, setPaused] = useState(false);
  const debounced = useDebounce(query, 250);

  const list = useAsync(
    () => logsApi.list({ ...debounced, limit: 500 }),
    [JSON.stringify(debounced)],
    { pollIntervalMs: paused ? undefined : 5_000 },
  );

  const handleDownload = async () => {
    try {
      const blob = await logsApi.download({
        unit: query.unit,
        since: query.since,
        until: query.until,
        priority: query.priority,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${query.unit ?? "bot"}-logs-${new Date().toISOString().slice(0, 19)}.txt`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось скачать лог");
    }
  };

  return (
    <div className="space-y-4">
      <SharedSectionHeader
        title="Логи системы"
        description="Журналы юнитов crypto-bot и crypto-api. Обновляются каждые 5 секунд."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setPaused((p) => !p)}>
              {paused ? <Play className="h-4 w-4 mr-2" /> : <Pause className="h-4 w-4 mr-2" />}
              {paused ? "Возобновить" : "Пауза"}
            </Button>
            <Button variant="outline" size="sm" onClick={handleDownload}>
              <Download className="h-4 w-4 mr-2" />
              Скачать
            </Button>
          </div>
        }
      />

      <Card>
        <CardContent className="p-4">
          <LogsFilters query={query} onChange={setQuery} />
        </CardContent>
      </Card>

      {list.loading && !list.data ? (
        <SharedLoadingRows rows={5} />
      ) : list.error ? (
        <SharedErrorState message={list.error.message} onRetry={list.refresh} />
      ) : (
        <LogsStream items={list.data?.items ?? []} autoScroll={!paused} />
      )}
    </div>
  );
}

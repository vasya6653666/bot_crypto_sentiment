/**
 * Полный экран «Подписчики Telegram»: статистика + таблица + панель рассылки.
 */
import { useState } from "react";
import { Search } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { useDebounce } from "@/app/shared/hooks/shared_use_debounce";
import { subscribersApi } from "./subscribers_api";
import { SubscribersTable } from "./subscribers_table";
import { SubscribersBroadcastPanel } from "./subscribers_broadcast_panel";

export function SubscribersView() {
  const [search, setSearch] = useState("");
  const [onlyActive, setOnlyActive] = useState(false);
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounce(search, 300);

  const stats = useAsync(() => subscribersApi.stats(), [], { pollIntervalMs: 30_000 });
  const list = useAsync(
    () =>
      subscribersApi.list({
        q: debouncedSearch || undefined,
        onlyActive,
        page,
        pageSize: 50,
      }),
    [debouncedSearch, onlyActive, page],
  );

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="Подписчики Telegram"
        description="Кто получает сигналы, частичный TP, ошибки и другие уведомления от бота"
      />

      {/* Статистика */}
      {stats.data && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <StatBlock label="Всего" value={stats.data.total} />
          <StatBlock label="Активных" value={stats.data.active} accent="emerald" />
          <StatBlock label="Заблокировали бота" value={stats.data.blocked} accent="red" />
          <StatBlock label="Админов" value={stats.data.admins} />
          <StatBlock label="Новые за 24ч" value={stats.data.new24h} />
          <StatBlock label="Новые за 7д" value={stats.data.new7d} />
        </div>
      )}

      {/* Фильтры */}
      <div className="flex items-center gap-3">
        <div className="relative max-w-md flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Поиск по нику, имени или фамилии"
            className="pl-9"
          />
        </div>
        <Button
          variant={onlyActive ? "default" : "outline"}
          size="sm"
          onClick={() => setOnlyActive((v) => !v)}
        >
          Только активные
        </Button>
      </div>

      {/* Таблица */}
      <Card>
        <CardContent className="p-4">
          {list.loading && !list.data ? (
            <SharedLoadingRows />
          ) : list.error ? (
            <SharedErrorState message={list.error.message} onRetry={list.refresh} />
          ) : (
            <SubscribersTable
              items={list.data?.items ?? []}
              onChanged={() => {
                void list.refresh();
                void stats.refresh();
              }}
            />
          )}
        </CardContent>
      </Card>

      {/* Рассылка */}
      <SubscribersBroadcastPanel onDone={() => void stats.refresh()} />
    </div>
  );
}

function StatBlock({
  label,
  value,
  accent,
}: {
  label: string;
  value: number;
  accent?: "emerald" | "red";
}) {
  const colorClass =
    accent === "emerald" ? "text-emerald-400" : accent === "red" ? "text-red-400" : "";
  return (
    <Card>
      <CardContent className="p-3">
        <div className="text-xs text-muted-foreground">{label}</div>
        <div className={`text-xl font-mono font-bold ${colorClass}`}>{value}</div>
      </CardContent>
    </Card>
  );
}

/**
 * Полный экран «Источники данных»: карточки источников + AI usage за неделю.
 */
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import { SharedMetricRow } from "@/app/shared/components/shared_metric_row";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { formatUsd } from "@/app/shared/format/format_currency";
import { sourcesApi } from "./sources_api";
import { SourcesCard } from "./sources_card";

export function SourcesView() {
  const list = useAsync(() => sourcesApi.list(), [], { pollIntervalMs: 30_000 });
  const usage = useAsync(() => sourcesApi.aiUsage(7), [], { pollIntervalMs: 60_000 });

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="Источники данных"
        description="Внешние сервисы, на которые опирается бот: их статус, латентность и доступность"
      />

      {list.loading && !list.data ? (
        <SharedLoadingRows rows={3} />
      ) : list.error ? (
        <SharedErrorState message={list.error.message} onRetry={list.refresh} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {(list.data ?? []).map((s) => (
            <SourcesCard key={s.name} source={s} onChanged={() => void list.refresh()} />
          ))}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-base">AI-прокси: использование за 7 дней</CardTitle>
        </CardHeader>
        <CardContent>
          {usage.loading && !usage.data ? (
            <SharedLoadingRows rows={2} />
          ) : usage.error ? (
            <SharedErrorState message={usage.error.message} onRetry={usage.refresh} />
          ) : usage.data && usage.data.requestsTotal > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8">
              <div>
                <SharedMetricRow label="Запросов всего" value={usage.data.requestsTotal} />
                <SharedMetricRow label="Из них с ошибкой" value={usage.data.requestsFailed} />
                <SharedMetricRow
                  label="Токенов израсходовано"
                  value={usage.data.tokensConsumed.toLocaleString("ru-RU")}
                />
                <SharedMetricRow label="Стоимость" value={formatUsd(usage.data.costUsd)} />
              </div>
              <div>
                {usage.data.days.map((d) => (
                  <SharedMetricRow
                    key={d.day}
                    label={d.day}
                    value={`${d.requestsTotal} запр. / ${d.tokensConsumed?.toLocaleString("ru-RU") ?? "—"} токенов`}
                  />
                ))}
              </div>
            </div>
          ) : (
            <SharedEmptyState
              title="Нет данных по использованию AI"
              description="Бот ещё не записывал статистику запросов к AI. Это появится автоматически после нескольких циклов сканирования."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

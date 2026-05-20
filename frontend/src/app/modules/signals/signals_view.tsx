/**
 * Полный экран «Сигналы» — таблица AI-решений с фильтрами и тестовой панелью.
 */
import { useCallback, useState } from "react";
import { Card, CardContent } from "@/app/components/ui/card";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { useDebounce } from "@/app/shared/hooks/shared_use_debounce";
import { useRealtime } from "@/app/shared/hooks/shared_use_realtime";
import { SignalsFilters } from "./signals_filters";
import { SignalsTable } from "./signals_table";
import { SignalsDetailModal } from "./signals_detail_modal";
import { SignalsTestPanel } from "./signals_test_panel";
import { signalsApi } from "./signals_api";
import type { SignalsListFilter } from "./signals_types";

export function SignalsView() {
  const [filter, setFilter] = useState<SignalsListFilter>({ pageSize: 50 });
  const debouncedFilter = useDebounce(filter, 250);
  const [detailId, setDetailId] = useState<string | null>(null);

  const { data, loading, error, refresh } = useAsync(
    () => signalsApi.list(debouncedFilter),
    [JSON.stringify(debouncedFilter)],
    { pollIntervalMs: 60_000 },
  );

  useRealtime("signals", useCallback(() => void refresh(), [refresh]));

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="AI-сигналы"
        description="Все решения Claude по токенам и итог решения бота"
      />

      <Card>
        <CardContent className="p-4">
          <SignalsFilters filter={filter} onChange={setFilter} />
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-4">
          {loading && !data ? (
            <SharedLoadingRows />
          ) : error ? (
            <SharedErrorState message={error.message} onRetry={refresh} />
          ) : (
            <SignalsTable
              signals={data?.items ?? []}
              onOpenDetail={(id) => setDetailId(id)}
            />
          )}
        </CardContent>
      </Card>

      <SignalsTestPanel />

      <SignalsDetailModal
        signalId={detailId}
        open={Boolean(detailId)}
        onOpenChange={(o) => !o && setDetailId(null)}
      />
    </div>
  );
}

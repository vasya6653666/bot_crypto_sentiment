/**
 * Полный экран «Управление сервисом».
 */
import { useCallback } from "react";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { useRealtime } from "@/app/shared/hooks/shared_use_realtime";
import { controlApi } from "./control_api";
import { ControlActionsPanel } from "./control_actions_panel";
import { ControlSystemInfo } from "./control_system_info";
import { ControlHealthCheck } from "./control_health_check";
import { ControlActionsLog } from "./control_actions_log";

export function ControlView() {
  const status = useAsync(() => controlApi.status(), [], { pollIntervalMs: 10_000 });
  const health = useAsync(() => controlApi.health(), [], { pollIntervalMs: 30_000 });
  const git = useAsync(() => controlApi.gitStatus(), [], { pollIntervalMs: 30_000 });
  const actions = useAsync(() => controlApi.actions(), [], { pollIntervalMs: 30_000 });

  // Реалтайм: события от бота — обновляем статус
  useRealtime(
    "bot",
    useCallback(() => {
      void status.refresh();
      void actions.refresh();
    }, [status, actions]),
  );

  const refreshAll = useCallback(() => {
    void status.refresh();
    void health.refresh();
    void git.refresh();
    void actions.refresh();
  }, [status, health, git, actions]);

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="Управление сервисом"
        description="Старт, стоп и перезапуск бота, проверка зависимостей, обновление кода"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {status.loading && !status.data ? (
          <SharedLoadingRows rows={3} />
        ) : status.error ? (
          <SharedErrorState message={status.error.message} onRetry={status.refresh} />
        ) : (
          <ControlSystemInfo status={status.data ?? undefined} git={git.data ?? undefined} />
        )}

        {health.loading && !health.data ? (
          <SharedLoadingRows rows={3} />
        ) : health.error ? (
          <SharedErrorState message={health.error.message} onRetry={health.refresh} />
        ) : (
          <ControlHealthCheck health={health.data ?? undefined} />
        )}
      </div>

      <ControlActionsPanel status={status.data ?? undefined} onAction={refreshAll} />

      {actions.loading && !actions.data ? (
        <SharedLoadingRows rows={3} />
      ) : actions.error ? (
        <SharedErrorState message={actions.error.message} onRetry={actions.refresh} />
      ) : (
        <ControlActionsLog items={actions.data ?? []} />
      )}
    </div>
  );
}

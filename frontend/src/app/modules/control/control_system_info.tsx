/**
 * Карточка системной информации: статус юнита, аптайм, ветка и коммит.
 */
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Badge } from "@/app/components/ui/badge";
import { SharedStatusDot } from "@/app/shared/components/shared_status_dot";
import { SharedMetricRow } from "@/app/shared/components/shared_metric_row";
import { formatTimeAgo, formatDuration } from "@/app/shared/format/format_time";
import type { GitStatus, ServiceStatus } from "./control_types";

const STATE_LABEL: Record<string, string> = {
  active: "Работает",
  inactive: "Остановлен",
  activating: "Запускается",
  failed: "Ошибка",
  unknown: "Неизвестно",
};

export function ControlSystemInfo({
  status,
  git,
}: {
  status?: ServiceStatus;
  git?: GitStatus;
}) {
  const dotStatus =
    status?.state === "active"
      ? "online"
      : status?.state === "failed"
        ? "offline"
        : status?.state === "activating"
          ? "warning"
          : "disabled";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base flex items-center gap-2">
          <SharedStatusDot status={dotStatus} pulsing={dotStatus === "online"} />
          Состояние сервиса
          {status && (
            <Badge variant="outline" className="ml-2">
              {STATE_LABEL[status.state] ?? status.state}
            </Badge>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-1">
        <SharedMetricRow label="PID" value={status?.mainPid ?? "—"} />
        <SharedMetricRow
          label="Запущен"
          value={status?.startedAt ? formatTimeAgo(status.startedAt) : "—"}
        />
        <SharedMetricRow
          label="Аптайм"
          value={
            status?.startedAt && status?.isActive
              ? formatDuration(status.startedAt)
              : "—"
          }
        />
        <SharedMetricRow label="Git ветка" value={status?.gitBranch ?? "—"} />
        <SharedMetricRow
          label="Git коммит"
          value={
            <span>
              {status?.gitCommit ?? "—"}
              {git?.dirty && (
                <Badge variant="destructive" className="ml-2">
                  dirty
                </Badge>
              )}
            </span>
          }
        />
        {git && (git.upstreamAhead > 0 || git.upstreamBehind > 0) && (
          <SharedMetricRow
            label="Сравнение с upstream"
            value={
              <span className="text-amber-400">
                ↑{git.upstreamAhead} / ↓{git.upstreamBehind}
              </span>
            }
          />
        )}
      </CardContent>
    </Card>
  );
}

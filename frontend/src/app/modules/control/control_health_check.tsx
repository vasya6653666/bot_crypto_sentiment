/**
 * Карточка health-check'а: статус каждого внешнего ресурса (БД, Redis, бот, config).
 */
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Badge } from "@/app/components/ui/badge";
import { SharedStatusDot } from "@/app/shared/components/shared_status_dot";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import type { HealthResponse } from "./control_types";

export function ControlHealthCheck({ health }: { health?: HealthResponse }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base flex items-center gap-2">
          Проверка зависимостей
          {health && (
            <Badge
              variant={health.overallOk ? "default" : "destructive"}
              className={health.overallOk ? "bg-emerald-600 hover:bg-emerald-700" : ""}
            >
              {health.overallOk ? "Все системы в норме" : "Проблема"}
            </Badge>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {!health || health.items.length === 0 ? (
          <SharedEmptyState title="Нет данных" />
        ) : (
          <div className="space-y-2">
            {health.items.map((it) => (
              <div
                key={it.name}
                className="flex items-center justify-between py-2 px-3 rounded border border-border/40"
              >
                <div className="flex items-center gap-2">
                  <SharedStatusDot status={it.ok ? "online" : "offline"} />
                  <span className="text-sm">{it.name}</span>
                </div>
                {it.detail && (
                  <span className="text-xs text-muted-foreground truncate max-w-[60%]" title={it.detail}>
                    {it.detail}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

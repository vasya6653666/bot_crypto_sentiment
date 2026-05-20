/**
 * Журнал последних действий по управлению сервисом.
 */
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Badge } from "@/app/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/app/components/ui/table";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import { formatDateTime } from "@/app/shared/format/format_time";
import type { ServiceActionLog } from "./control_types";

const ACTION_LABEL: Record<string, string> = {
  start: "Старт",
  stop: "Стоп",
  restart: "Перезапуск",
  git_pull: "git pull",
  reload_config: "Перезагрузка конфига",
};

export function ControlActionsLog({ items }: { items: ServiceActionLog[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Журнал действий</CardTitle>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <SharedEmptyState
            title="Журнал пока пуст"
            description="После первого старт/стоп/рестарт здесь появятся записи."
          />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Время</TableHead>
                  <TableHead>Действие</TableHead>
                  <TableHead>Результат</TableHead>
                  <TableHead>Длительность</TableHead>
                  <TableHead>Вывод</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
              {items.map((it) => (
                <TableRow key={it.id}>
                  <TableCell className="text-xs text-muted-foreground whitespace-nowrap">
                    {formatDateTime(it.createdAt)}
                  </TableCell>
                  <TableCell>{ACTION_LABEL[it.action] ?? it.action}</TableCell>
                  <TableCell>
                    {it.result === "success" ? (
                      <Badge className="bg-emerald-600 hover:bg-emerald-700">Успех</Badge>
                    ) : it.result === "partial" ? (
                      <Badge variant="secondary">Частично</Badge>
                    ) : (
                      <Badge variant="destructive">Ошибка</Badge>
                    )}
                  </TableCell>
                  <TableCell className="text-xs font-mono">
                    {it.durationMs !== null ? `${it.durationMs} мс` : "—"}
                  </TableCell>
                  <TableCell
                    className="text-xs text-muted-foreground font-mono max-w-[400px] truncate"
                    title={it.output ?? ""}
                  >
                    {it.output ?? "—"}
                  </TableCell>
                </TableRow>
              ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

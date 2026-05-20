/**
 * Таблица подписчиков. Колонки: пользователь, статус, флаги, дата подписки, действия.
 */
import { useCallback, useState } from "react";
import { Trash2, BellOff, Bell, ShieldCheck, Shield } from "lucide-react";
import { toast } from "sonner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/app/components/ui/table";
import { Badge } from "@/app/components/ui/badge";
import { Button } from "@/app/components/ui/button";
import { SharedConfirmDialog } from "@/app/shared/components/shared_confirm_dialog";
import { SharedEmptyState } from "@/app/shared/components/shared_empty_state";
import { formatTimeAgo } from "@/app/shared/format/format_time";
import { subscribersApi } from "./subscribers_api";
import type { Subscriber } from "./subscribers_types";

export function SubscribersTable({
  items,
  onChanged,
}: {
  items: Subscriber[];
  onChanged: () => void;
}) {
  const [removing, setRemoving] = useState<Subscriber | null>(null);

  const handleToggleNotifications = useCallback(
    async (sub: Subscriber) => {
      try {
        await subscribersApi.patch(sub.chatId, {
          notificationsEnabled: !sub.notificationsEnabled,
        });
        toast.success(sub.notificationsEnabled ? "Уведомления выключены" : "Уведомления включены");
        onChanged();
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Не удалось обновить");
      }
    },
    [onChanged],
  );

  const handleToggleAdmin = useCallback(
    async (sub: Subscriber) => {
      try {
        await subscribersApi.patch(sub.chatId, { isAdmin: !sub.isAdmin });
        toast.success(sub.isAdmin ? "Снят флаг администратора" : "Назначен администратором");
        onChanged();
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Не удалось обновить");
      }
    },
    [onChanged],
  );

  const handleRemove = useCallback(async () => {
    if (!removing) return;
    try {
      await subscribersApi.remove(removing.chatId);
      toast.success("Подписчик удалён");
      onChanged();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось удалить");
    } finally {
      setRemoving(null);
    }
  }, [removing, onChanged]);

  if (items.length === 0) {
    return (
      <SharedEmptyState
        title="Подписчиков пока нет"
        description="Когда пользователи напишут /start боту в Telegram, они появятся здесь."
      />
    );
  }

  return (
    <>
      <div className="overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Пользователь</TableHead>
              <TableHead>Chat ID</TableHead>
              <TableHead>Статус</TableHead>
              <TableHead>Подписан</TableHead>
              <TableHead className="text-right">Действия</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
          {items.map((s) => {
            const displayName =
              [s.firstName, s.lastName].filter(Boolean).join(" ") ||
              s.username ||
              "—";
            return (
              <TableRow key={s.chatId}>
                <TableCell>
                  <div className="space-y-0.5">
                    <div className="font-medium">{displayName}</div>
                    {s.username && (
                      <div className="text-xs text-muted-foreground">@{s.username}</div>
                    )}
                  </div>
                </TableCell>
                <TableCell className="font-mono text-xs">{s.chatId}</TableCell>
                <TableCell>
                  <div className="flex flex-wrap gap-1">
                    {s.isAdmin && <Badge>Админ</Badge>}
                    {s.isBlockedByUser ? (
                      <Badge variant="destructive">Заблокировал бота</Badge>
                    ) : s.notificationsEnabled ? (
                      <Badge variant="default" className="bg-emerald-600 hover:bg-emerald-700">
                        Активен
                      </Badge>
                    ) : (
                      <Badge variant="secondary">Тишина</Badge>
                    )}
                  </div>
                </TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {formatTimeAgo(s.subscribedAt)}
                </TableCell>
                <TableCell className="text-right">
                  <div className="flex justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      title={s.notificationsEnabled ? "Выключить уведомления" : "Включить уведомления"}
                      onClick={() => void handleToggleNotifications(s)}
                    >
                      {s.notificationsEnabled ? (
                        <Bell className="h-4 w-4" />
                      ) : (
                        <BellOff className="h-4 w-4" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      title={s.isAdmin ? "Снять админа" : "Назначить админом"}
                      onClick={() => void handleToggleAdmin(s)}
                    >
                      {s.isAdmin ? (
                        <ShieldCheck className="h-4 w-4 text-emerald-400" />
                      ) : (
                        <Shield className="h-4 w-4" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-red-500 hover:text-red-600"
                      title="Удалить подписчика"
                      onClick={() => setRemoving(s)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            );
          })}
          </TableBody>
        </Table>
      </div>

      <SharedConfirmDialog
        open={Boolean(removing)}
        onOpenChange={(o) => !o && setRemoving(null)}
        title="Удалить подписчика?"
        description={`Подписчик ${removing?.chatId} больше не будет получать уведомления. Действие необратимо.`}
        confirmLabel="Удалить"
        destructive
        onConfirm={handleRemove}
      />
    </>
  );
}

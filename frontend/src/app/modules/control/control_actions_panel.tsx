/**
 * Панель кнопок управления сервисом: старт, стоп, рестарт, git pull.
 *
 * Все действия проходят через подтверждение для критичных. У потенциально
 * долгих (git pull, restart) показываем индикатор «выполняется».
 */
import { useState } from "react";
import { Play, RefreshCcw, Square, GitMerge } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Button } from "@/app/components/ui/button";
import { SharedConfirmDialog } from "@/app/shared/components/shared_confirm_dialog";
import { controlApi } from "./control_api";
import type { ServiceStatus } from "./control_types";

type Pending = "start" | "stop" | "restart" | "git_pull" | null;

export function ControlActionsPanel({
  status,
  onAction,
}: {
  status?: ServiceStatus;
  onAction: () => void;
}) {
  const [pending, setPending] = useState<Pending>(null);
  const [confirmStop, setConfirmStop] = useState(false);
  const [confirmGitPull, setConfirmGitPull] = useState(false);
  const [running, setRunning] = useState(false);

  const isActive = status?.isActive === true;

  const run = async (action: Pending, fn: () => Promise<unknown>, successMsg: string) => {
    setRunning(true);
    setPending(action);
    try {
      await fn();
      toast.success(successMsg);
      onAction();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Ошибка выполнения");
    } finally {
      setRunning(false);
      setPending(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Действия с сервисом</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Button
            variant="default"
            disabled={isActive || running}
            onClick={() => void run("start", controlApi.start, "Сервис запущен")}
            className="bg-emerald-600 hover:bg-emerald-700"
          >
            <Play className="h-4 w-4 mr-2" />
            {pending === "start" ? "Запуск…" : "Старт"}
          </Button>

          <Button
            variant="outline"
            disabled={!isActive || running}
            onClick={() => setConfirmStop(true)}
          >
            <Square className="h-4 w-4 mr-2" />
            {pending === "stop" ? "Остановка…" : "Стоп"}
          </Button>

          <Button
            variant="outline"
            disabled={running}
            onClick={() => void run("restart", controlApi.restart, "Сервис перезапущен")}
          >
            <RefreshCcw className="h-4 w-4 mr-2" />
            {pending === "restart" ? "Перезапуск…" : "Перезапуск"}
          </Button>

          <Button
            variant="outline"
            disabled={running}
            onClick={() => setConfirmGitPull(true)}
          >
            <GitMerge className="h-4 w-4 mr-2" />
            {pending === "git_pull" ? "Обновление…" : "git pull"}
          </Button>
        </div>
      </CardContent>

      <SharedConfirmDialog
        open={confirmStop}
        onOpenChange={setConfirmStop}
        title="Остановить бота?"
        description="Если есть открытые позиции, они останутся в БД, но бот перестанет их мониторить до следующего запуска."
        confirmLabel="Остановить"
        destructive
        onConfirm={() => void run("stop", controlApi.stop, "Сервис остановлен")}
      />

      <SharedConfirmDialog
        open={confirmGitPull}
        onOpenChange={setConfirmGitPull}
        title="Обновить код из git?"
        description="Будет выполнен git pull --ff-only в /home/crypto_bot. После обновления может потребоваться перезапуск бота."
        confirmLabel="Запустить"
        onConfirm={() => void run("git_pull", controlApi.gitPull, "Обновление выполнено")}
      />
    </Card>
  );
}

/**
 * Панель массовой рассылки. Текстовое поле + флажок «только админам» + кнопка отправить.
 * После отправки показывает результат с числом доставленных/неудачных.
 */
import { useState } from "react";
import { Send } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Textarea } from "@/app/components/ui/textarea";
import { Button } from "@/app/components/ui/button";
import { Label } from "@/app/components/ui/label";
import { Checkbox } from "@/app/components/ui/checkbox";
import { Badge } from "@/app/components/ui/badge";
import { SharedConfirmDialog } from "@/app/shared/components/shared_confirm_dialog";
import { subscribersApi } from "./subscribers_api";
import type { Broadcast } from "./subscribers_types";

const MAX_LEN = 4096;

export function SubscribersBroadcastPanel({ onDone }: { onDone?: () => void }) {
  const [text, setText] = useState("");
  const [onlyAdmins, setOnlyAdmins] = useState(false);
  const [sending, setSending] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [last, setLast] = useState<Broadcast | null>(null);

  const send = async () => {
    setSending(true);
    try {
      const result = await subscribersApi.broadcast(text.trim(), onlyAdmins);
      setLast(result);
      const ok = result.recipientsDelivered;
      const fail = result.recipientsFailed;
      toast.success(`Отправлено: ${ok} ✓ / ${fail} ✗`);
      setText("");
      onDone?.();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось отправить");
    } finally {
      setSending(false);
    }
  };

  const charCount = text.length;
  const overLimit = charCount > MAX_LEN;
  const empty = text.trim().length === 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Массовая рассылка</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="space-y-2">
          <Label htmlFor="broadcast-text">Текст сообщения</Label>
          <Textarea
            id="broadcast-text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Поддерживается HTML: <b>жирный</b>, <i>курсив</i>, <code>код</code>"
            rows={5}
            disabled={sending}
          />
          <div className="flex justify-between text-xs text-muted-foreground">
            <span>HTML-форматирование (Telegram parse_mode = HTML)</span>
            <span className={overLimit ? "text-red-500" : ""}>
              {charCount} / {MAX_LEN}
            </span>
          </div>
        </div>

        <label className="flex items-center gap-2 text-sm">
          <Checkbox
            checked={onlyAdmins}
            onCheckedChange={(v) => setOnlyAdmins(v === true)}
            disabled={sending}
          />
          Отправить только администраторам
        </label>

        <div className="flex items-center gap-3">
          <Button onClick={() => setConfirmOpen(true)} disabled={empty || overLimit || sending}>
            <Send className="h-4 w-4 mr-2" />
            {sending ? "Отправка…" : "Отправить"}
          </Button>
          {last && (
            <div className="flex items-center gap-2 text-sm">
              <Badge variant="outline">Последняя рассылка</Badge>
              <span className="text-muted-foreground">
                ✓ {last.recipientsDelivered} • ✗ {last.recipientsFailed} из {last.recipientsTotal}
              </span>
            </div>
          )}
        </div>
      </CardContent>

      <SharedConfirmDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Отправить рассылку?"
        description={
          onlyAdmins
            ? "Сообщение получат только администраторы."
            : "Сообщение получат ВСЕ активные подписчики бота. Действие необратимо."
        }
        confirmLabel="Отправить"
        onConfirm={send}
      />
    </Card>
  );
}

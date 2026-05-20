/**
 * Вкладка «Telegram-уведомления».
 */
import { useEffect, useState } from "react";
import { Send } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Switch } from "@/app/components/ui/switch";
import { Button } from "@/app/components/ui/button";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { settingsApi } from "./settings_api";
import { SettingsFieldRow } from "./settings_field_row";
import type { NotifierSettings } from "./settings_types";

export function SettingsNotifierTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, error, refresh } = useAsync(() => settingsApi.getNotifier(), []);
  const [draft, setDraft] = useState<NotifierSettings | null>(null);
  const [tokenDraft, setTokenDraft] = useState("");
  const [testChatId, setTestChatId] = useState<number | "">("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) {
      setDraft(data);
      setTestChatId(data.adminChatId ?? "");
    }
  }, [data]);

  if (loading && !draft) return <SharedLoadingRows />;
  if (error) return <SharedErrorState message={error.message} onRetry={refresh} />;
  if (!draft) return null;

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.putNotifier({
        enabled: draft.enabled,
        botToken: tokenDraft.trim() || undefined,
        adminChatId: draft.adminChatId,
      });
      setTokenDraft("");
      toast.success("Сохранено");
      await refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось сохранить");
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    if (testChatId === "") {
      toast.error("Укажите chat_id для теста");
      return;
    }
    try {
      const res = await settingsApi.testNotifier(Number(testChatId));
      if (res.ok) {
        toast.success("Сообщение отправлено");
      } else {
        toast.error(`Ошибка: ${res.errorMessage ?? res.errorCode ?? "неизвестно"}`);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось отправить");
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Telegram-нотификатор</CardTitle>
      </CardHeader>
      <CardContent>
        <SettingsFieldRow label="Включён">
          <Switch
            checked={draft.enabled}
            onCheckedChange={(v) => setDraft({ ...draft, enabled: v })}
            disabled={!canEdit}
          />
        </SettingsFieldRow>
        <SettingsFieldRow label="Bot token" hint={draft.botTokenSet ? `Текущий: ${draft.botTokenMasked}` : "Не задан"}>
          <Input
            type="password"
            value={tokenDraft}
            onChange={(e) => setTokenDraft(e.target.value)}
            placeholder={draft.botTokenSet ? "оставьте пустым чтобы не менять" : "123456:ABC..."}
            disabled={!canEdit}
          />
        </SettingsFieldRow>
        <SettingsFieldRow label="Chat ID администратора" hint="Получает уведомления об ошибках">
          <Input
            type="number"
            value={draft.adminChatId ?? ""}
            onChange={(e) =>
              setDraft({ ...draft, adminChatId: e.target.value ? parseInt(e.target.value) : null })
            }
            disabled={!canEdit}
          />
        </SettingsFieldRow>

        <SettingsFieldRow label="Тестовая отправка" hint="Отправит «✅ Проверка из панели управления»">
          <div className="flex gap-2">
            <Input
              type="number"
              value={testChatId}
              onChange={(e) => setTestChatId(e.target.value ? parseInt(e.target.value) : "")}
              placeholder="chat_id"
              disabled={!canEdit}
              className="max-w-[180px]"
            />
            <Button variant="outline" onClick={handleTest} disabled={!canEdit}>
              <Send className="h-4 w-4 mr-2" />
              Тест
            </Button>
          </div>
        </SettingsFieldRow>

        {canEdit && (
          <div className="flex justify-end pt-4">
            <Button onClick={handleSave} disabled={saving}>
              {saving ? "Сохранение…" : "Сохранить"}
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

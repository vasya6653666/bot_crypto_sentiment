/**
 * Вкладка «Системные» — общий уровень логов и интервал сканирования.
 */
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/app/components/ui/select";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { settingsApi } from "./settings_api";
import { SettingsFieldRow } from "./settings_field_row";
import type { SystemSettings } from "./settings_types";

export function SettingsSystemTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, error, refresh } = useAsync(() => settingsApi.getSystem(), []);
  const [draft, setDraft] = useState<SystemSettings | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) setDraft(data);
  }, [data]);

  if (loading && !draft) return <SharedLoadingRows />;
  if (error) return <SharedErrorState message={error.message} onRetry={refresh} />;
  if (!draft) return null;

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.putSystem(draft);
      toast.success("Сохранено");
      await refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось сохранить");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Системные</CardTitle>
      </CardHeader>
      <CardContent>
        <SettingsFieldRow label="Уровень логов" hint="DEBUG — всё, INFO — стандарт, ERROR — только ошибки">
          <Select
            value={draft.logLevel}
            onValueChange={(v) => setDraft({ ...draft, logLevel: v })}
            disabled={!canEdit}
          >
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="DEBUG">DEBUG</SelectItem>
              <SelectItem value="INFO">INFO</SelectItem>
              <SelectItem value="WARNING">WARNING</SelectItem>
              <SelectItem value="ERROR">ERROR</SelectItem>
            </SelectContent>
          </Select>
        </SettingsFieldRow>
        <SettingsFieldRow label="Интервал сканирования, сек">
          <Input
            type="number"
            value={draft.scanIntervalSeconds}
            onChange={(e) =>
              setDraft({ ...draft, scanIntervalSeconds: parseInt(e.target.value) || 30 })
            }
            disabled={!canEdit}
          />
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

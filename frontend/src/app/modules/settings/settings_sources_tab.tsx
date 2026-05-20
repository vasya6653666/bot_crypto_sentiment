/**
 * Вкладка «Источники» — настройки парсеров (Telegram, Reddit, Pump.fun).
 */
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Switch } from "@/app/components/ui/switch";
import { Button } from "@/app/components/ui/button";
import { Textarea } from "@/app/components/ui/textarea";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { settingsApi } from "./settings_api";
import { SettingsFieldRow } from "./settings_field_row";
import type { SourcesSettings, SourcesUpdate } from "./settings_types";

export function SettingsSourcesTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, error, refresh } = useAsync(() => settingsApi.getSources(), []);
  const [draft, setDraft] = useState<SourcesSettings | null>(null);
  const [secrets, setSecrets] = useState<{ apiHash?: string; redditSecret?: string }>({});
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
      const payload: SourcesUpdate = {
        telegram: { ...draft.telegram, ...(secrets.apiHash ? { apiHash: secrets.apiHash } : {}) },
        reddit: { ...draft.reddit, ...(secrets.redditSecret ? { clientSecret: secrets.redditSecret } : {}) },
        pumpfun: draft.pumpfun,
      };
      await settingsApi.putSources(payload);
      setSecrets({});
      toast.success("Настройки источников сохранены");
      await refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось сохранить");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Telegram */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Telegram-парсер (Telethon)</CardTitle>
        </CardHeader>
        <CardContent>
          <SettingsFieldRow label="API ID" hint="Получить на my.telegram.org">
            <Input
              type="number"
              value={draft.telegram.apiId ?? ""}
              onChange={(e) =>
                setDraft({ ...draft, telegram: { ...draft.telegram, apiId: parseInt(e.target.value) || null } })
              }
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="API hash">
            <Input
              type="password"
              value={secrets.apiHash ?? ""}
              onChange={(e) => setSecrets({ ...secrets, apiHash: e.target.value })}
              placeholder={draft.telegram.apiHashSet ? "оставьте пустым чтобы не менять" : ""}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Каналы (по строке на канал)">
            <Textarea
              value={draft.telegram.channels.join("\n")}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  telegram: {
                    ...draft.telegram,
                    channels: e.target.value
                      .split(/\r?\n/)
                      .map((s) => s.trim())
                      .filter(Boolean),
                  },
                })
              }
              rows={4}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
        </CardContent>
      </Card>

      {/* Reddit */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Reddit</CardTitle>
        </CardHeader>
        <CardContent>
          <SettingsFieldRow label="Включён">
            <Switch
              checked={draft.reddit.enabled}
              onCheckedChange={(v) => setDraft({ ...draft, reddit: { ...draft.reddit, enabled: v } })}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Client ID">
            <Input
              value={draft.reddit.clientId ?? ""}
              onChange={(e) => setDraft({ ...draft, reddit: { ...draft.reddit, clientId: e.target.value } })}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Client secret">
            <Input
              type="password"
              value={secrets.redditSecret ?? ""}
              onChange={(e) => setSecrets({ ...secrets, redditSecret: e.target.value })}
              placeholder={draft.reddit.clientSecretSet ? "оставьте пустым чтобы не менять" : ""}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Сабреддиты (по строке)">
            <Textarea
              value={draft.reddit.subreddits.join("\n")}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  reddit: {
                    ...draft.reddit,
                    subreddits: e.target.value
                      .split(/\r?\n/)
                      .map((s) => s.trim())
                      .filter(Boolean),
                  },
                })
              }
              rows={3}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Лимит постов на сабреддит">
            <Input
              type="number"
              value={draft.reddit.limitPerSubreddit}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  reddit: { ...draft.reddit, limitPerSubreddit: parseInt(e.target.value) || 25 },
                })
              }
              disabled={!canEdit}
            />
          </SettingsFieldRow>
        </CardContent>
      </Card>

      {/* Pump.fun */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Pump.fun</CardTitle>
        </CardHeader>
        <CardContent>
          <SettingsFieldRow label="Включён" hint="Cloudflare режет серверные запросы — обычно отключён">
            <Switch
              checked={draft.pumpfun.enabled}
              onCheckedChange={(v) => setDraft({ ...draft, pumpfun: { ...draft.pumpfun, enabled: v } })}
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Мин. market cap, $">
            <Input
              type="number"
              value={draft.pumpfun.minMarketCapUsd}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  pumpfun: { ...draft.pumpfun, minMarketCapUsd: parseFloat(e.target.value) || 0 },
                })
              }
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Макс. возраст, ч">
            <Input
              type="number"
              step={0.25}
              value={draft.pumpfun.maxAgeHours}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  pumpfun: { ...draft.pumpfun, maxAgeHours: parseFloat(e.target.value) || 0 },
                })
              }
              disabled={!canEdit}
            />
          </SettingsFieldRow>
          <SettingsFieldRow label="Лимит токенов в выдаче">
            <Input
              type="number"
              value={draft.pumpfun.limit}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  pumpfun: { ...draft.pumpfun, limit: parseInt(e.target.value) || 50 },
                })
              }
              disabled={!canEdit}
            />
          </SettingsFieldRow>
        </CardContent>
      </Card>

      {canEdit && (
        <div className="flex justify-end">
          <Button onClick={handleSave} disabled={saving}>
            {saving ? "Сохранение…" : "Сохранить все источники"}
          </Button>
        </div>
      )}
    </div>
  );
}

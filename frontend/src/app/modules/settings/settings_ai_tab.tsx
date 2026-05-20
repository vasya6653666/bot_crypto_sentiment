/**
 * Вкладка «AI» — настройки Claude и редактор системного промпта с историей.
 */
import { useEffect, useState } from "react";
import { History, Save } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Textarea } from "@/app/components/ui/textarea";
import { Switch } from "@/app/components/ui/switch";
import { Button } from "@/app/components/ui/button";
import { Badge } from "@/app/components/ui/badge";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { SharedConfirmDialog } from "@/app/shared/components/shared_confirm_dialog";
import { formatDateTime } from "@/app/shared/format/format_time";
import { settingsApi } from "./settings_api";
import { SettingsFieldRow } from "./settings_field_row";
import type { AiSettings, AiSettingsUpdate } from "./settings_types";

export function SettingsAiTab({ canEdit }: { canEdit: boolean }) {
  const ai = useAsync(() => settingsApi.getAi(), []);
  const prompt = useAsync(() => settingsApi.getPrompt(), []);
  const versions = useAsync(() => settingsApi.listPrompts(), []);

  const [draft, setDraft] = useState<AiSettings | null>(null);
  const [apiKeyDraft, setApiKeyDraft] = useState("");
  const [savingAi, setSavingAi] = useState(false);

  const [systemPromptDraft, setSystemPromptDraft] = useState("");
  const [savingPrompt, setSavingPrompt] = useState(false);
  const [rollingBack, setRollingBack] = useState<string | null>(null);

  useEffect(() => {
    if (ai.data) setDraft(ai.data);
  }, [ai.data]);
  useEffect(() => {
    if (prompt.data) setSystemPromptDraft(prompt.data.systemPrompt);
  }, [prompt.data]);

  const set = <K extends keyof AiSettings>(key: K, value: AiSettings[K]) => {
    if (!draft) return;
    setDraft({ ...draft, [key]: value });
  };

  const handleSaveAi = async () => {
    if (!draft) return;
    setSavingAi(true);
    try {
      const payload: AiSettingsUpdate = {
        baseUrl: draft.baseUrl ?? "",
        model: draft.model,
        maxTokens: draft.maxTokens,
        minScoreToBuy: draft.minScoreToBuy,
        minConfidence: draft.minConfidence,
        maxScamProbability: draft.maxScamProbability,
        blockExtremeRisk: draft.blockExtremeRisk,
      };
      if (apiKeyDraft.trim()) payload.apiKey = apiKeyDraft.trim();
      await settingsApi.putAi(payload);
      setApiKeyDraft("");
      toast.success("Настройки AI сохранены");
      await ai.refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось сохранить");
    } finally {
      setSavingAi(false);
    }
  };

  const handleSavePrompt = async () => {
    setSavingPrompt(true);
    try {
      await settingsApi.putPrompt({
        systemPrompt: systemPromptDraft,
        userPromptTemplate: prompt.data?.userPromptTemplate ?? "",
        modelName: ai.data?.model,
      });
      toast.success("Новая версия промпта сохранена и активирована");
      await Promise.all([prompt.refresh(), versions.refresh()]);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось сохранить");
    } finally {
      setSavingPrompt(false);
    }
  };

  const handleRollback = async () => {
    if (!rollingBack) return;
    try {
      await settingsApi.rollbackPrompt(rollingBack);
      toast.success("Версия активирована");
      await Promise.all([prompt.refresh(), versions.refresh()]);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось откатить");
    } finally {
      setRollingBack(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Параметры AI */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Подключение к Claude</CardTitle>
        </CardHeader>
        <CardContent className="space-y-1">
          {ai.loading && !draft ? (
            <SharedLoadingRows />
          ) : ai.error ? (
            <SharedErrorState message={ai.error.message} onRetry={ai.refresh} />
          ) : draft ? (
            <>
              <SettingsFieldRow label="Base URL" hint="Пусто = прямой Anthropic. Иначе — URL прокси.">
                <Input
                  value={draft.baseUrl ?? ""}
                  onChange={(e) => set("baseUrl", e.target.value)}
                  placeholder="https://api.anthropic.com"
                  disabled={!canEdit}
                />
              </SettingsFieldRow>
              <SettingsFieldRow label="Модель">
                <Input
                  value={draft.model}
                  onChange={(e) => set("model", e.target.value)}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>
              <SettingsFieldRow label="Max tokens" hint="Длина ответа Claude">
                <Input
                  type="number"
                  value={draft.maxTokens}
                  onChange={(e) => set("maxTokens", parseInt(e.target.value) || 0)}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>
              <SettingsFieldRow
                label="API ключ"
                hint={draft.apiKeySet ? `Текущий: ${draft.apiKeyMasked}. Введите новый чтобы заменить.` : "Не задан"}
              >
                <Input
                  type="password"
                  value={apiKeyDraft}
                  onChange={(e) => setApiKeyDraft(e.target.value)}
                  placeholder={draft.apiKeySet ? "оставьте пустым чтобы не менять" : "sk-..."}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>

              <h4 className="font-semibold pt-3">Пороги решений</h4>

              <SettingsFieldRow label="Мин. score для BUY" hint="0.72 — рекомендуемый">
                <Input
                  type="number"
                  step={0.01}
                  min={0}
                  max={1}
                  value={draft.minScoreToBuy}
                  onChange={(e) => set("minScoreToBuy", parseFloat(e.target.value) || 0)}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>
              <SettingsFieldRow label="Мин. confidence" hint="Уверенность модели в анализе">
                <Input
                  type="number"
                  step={0.05}
                  min={0}
                  max={1}
                  value={draft.minConfidence}
                  onChange={(e) => set("minConfidence", parseFloat(e.target.value) || 0)}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>
              <SettingsFieldRow label="Макс. вероятность скама" hint="0.45 — отсекает явные скамы">
                <Input
                  type="number"
                  step={0.05}
                  min={0}
                  max={1}
                  value={draft.maxScamProbability}
                  onChange={(e) => set("maxScamProbability", parseFloat(e.target.value) || 0)}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>
              <SettingsFieldRow label="Блокировать EXTREME risk">
                <Switch
                  checked={draft.blockExtremeRisk}
                  onCheckedChange={(v) => set("blockExtremeRisk", v)}
                  disabled={!canEdit}
                />
              </SettingsFieldRow>

              {canEdit && (
                <div className="flex justify-end pt-4">
                  <Button onClick={handleSaveAi} disabled={savingAi}>
                    {savingAi ? "Сохранение…" : "Сохранить"}
                  </Button>
                </div>
              )}
            </>
          ) : null}
        </CardContent>
      </Card>

      {/* Промпт */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-base flex items-center gap-2">
            Системный промпт
            {prompt.data?.versionNumber !== null && prompt.data?.versionNumber !== undefined && (
              <Badge variant="outline">v{prompt.data.versionNumber}</Badge>
            )}
          </CardTitle>
          {versions.data && versions.data.length > 0 && (
            <span className="text-xs text-muted-foreground flex items-center gap-1">
              <History className="h-3.5 w-3.5" />
              версий: {versions.data.length}
            </span>
          )}
        </CardHeader>
        <CardContent className="space-y-3">
          <Textarea
            value={systemPromptDraft}
            onChange={(e) => setSystemPromptDraft(e.target.value)}
            rows={16}
            className="font-mono text-xs"
            disabled={!canEdit}
          />
          {canEdit && (
            <div className="flex justify-end">
              <Button onClick={handleSavePrompt} disabled={savingPrompt || systemPromptDraft.trim().length < 10}>
                <Save className="h-4 w-4 mr-2" />
                {savingPrompt ? "Сохранение…" : "Сохранить как новую версию"}
              </Button>
            </div>
          )}

          {versions.data && versions.data.length > 0 && (
            <div className="pt-2">
              <h4 className="text-xs font-medium text-muted-foreground mb-2">История версий</h4>
              <div className="space-y-1.5">
                {versions.data.map((v) => (
                  <div
                    key={v.versionId ?? `v${v.versionNumber}`}
                    className="flex items-center justify-between py-1.5 px-3 rounded border border-border/40"
                  >
                    <div className="flex items-center gap-2 text-sm">
                      <Badge variant={v.isActive ? "default" : "outline"}>
                        v{v.versionNumber}
                      </Badge>
                      {v.isActive && <span className="text-xs text-emerald-400">активная</span>}
                      <span className="text-xs text-muted-foreground">
                        {v.createdAt && formatDateTime(v.createdAt)}
                      </span>
                      <span className="text-xs text-muted-foreground">{v.modelName}</span>
                    </div>
                    {canEdit && !v.isActive && v.versionId && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setRollingBack(v.versionId)}
                      >
                        Активировать
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <SharedConfirmDialog
        open={Boolean(rollingBack)}
        onOpenChange={(o) => !o && setRollingBack(null)}
        title="Активировать эту версию промпта?"
        description="Текущая активная версия будет деактивирована. Бот будет использовать выбранную версию при следующем перезапуске."
        confirmLabel="Активировать"
        onConfirm={handleRollback}
      />
    </div>
  );
}

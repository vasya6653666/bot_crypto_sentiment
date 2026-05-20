/**
 * Вкладка «Стратегия» — фильтры обнаружения + risk-management.
 */
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { settingsApi } from "./settings_api";
import { SettingsFieldRow } from "./settings_field_row";
import type { StrategySettings } from "./settings_types";

export function SettingsStrategyTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, error, refresh } = useAsync(() => settingsApi.getStrategy(), []);
  const [draft, setDraft] = useState<StrategySettings | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) setDraft(data);
  }, [data]);

  const set = <K extends keyof StrategySettings>(key: K, value: StrategySettings[K]) => {
    if (!draft) return;
    setDraft({ ...draft, [key]: value });
  };

  const handleSave = async () => {
    if (!draft) return;
    setSaving(true);
    try {
      await settingsApi.putStrategy(draft);
      toast.success("Параметры стратегии сохранены");
      await refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось сохранить");
    } finally {
      setSaving(false);
    }
  };

  if (loading && !draft) return <SharedLoadingRows />;
  if (error) return <SharedErrorState message={error.message} onRetry={refresh} />;
  if (!draft) return null;

  return (
    <Card>
      <CardContent className="p-6 space-y-1">
        <h3 className="font-semibold">Торговля</h3>

        <SettingsFieldRow label="Размер позиции, $" hint="Сколько вкладывать в одну сделку">
          <NumberInput value={draft.maxPositionUsd} onChange={(v) => set("maxPositionUsd", v)} step={0.5} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Общий бюджет, $" hint="Лимит на все одновременные позиции">
          <NumberInput value={draft.totalBudgetUsd} onChange={(v) => set("totalBudgetUsd", v)} step={5} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Take-Profit, ×" hint="Полный TP при цене × от входа">
          <NumberInput value={draft.takeProfitMultiplier} onChange={(v) => set("takeProfitMultiplier", v)} step={0.1} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Stop-Loss, %" hint="Выход при просадке от входа">
          <NumberInput value={draft.stopLossPercent} onChange={(v) => set("stopLossPercent", v)} step={1} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Макс. одновременных позиций">
          <NumberInput value={draft.maxConcurrentPositions} onChange={(v) => set("maxConcurrentPositions", v)} step={1} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Дневной лимит убытков, $" hint="После этого бот замораживает торговлю до конца дня">
          <NumberInput value={draft.dailyLossLimitUsd} onChange={(v) => set("dailyLossLimitUsd", v)} step={1} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Cooldown между сделками, сек">
          <NumberInput value={draft.cooldownSeconds} onChange={(v) => set("cooldownSeconds", v)} step={30} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Slippage, bps" hint="100 bps = 1%. Для свежих токенов 800 = 8%">
          <NumberInput value={draft.slippageBps} onChange={(v) => set("slippageBps", v)} step={100} disabled={!canEdit} />
        </SettingsFieldRow>

        <h3 className="font-semibold pt-4">Фильтры обнаружения (DexScreener)</h3>
        <SettingsFieldRow label="Мин. ликвидность, $">
          <NumberInput value={draft.minLiquidityUsd} onChange={(v) => set("minLiquidityUsd", v)} step={1000} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Мин. объём 24ч, $">
          <NumberInput value={draft.minVolume24hUsd} onChange={(v) => set("minVolume24hUsd", v)} step={1000} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Макс. возраст токена, ч" hint="0.75 = 45 минут (Fresh Launch)">
          <NumberInput value={draft.maxTokenAgeHours} onChange={(v) => set("maxTokenAgeHours", v)} step={0.25} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Мин. соотношение buy/sell">
          <NumberInput value={draft.minBuySellRatio} onChange={(v) => set("minBuySellRatio", v)} step={0.1} disabled={!canEdit} />
        </SettingsFieldRow>
        <SettingsFieldRow label="Мин. число холдеров">
          <NumberInput value={draft.minHolders} onChange={(v) => set("minHolders", v)} step={5} disabled={!canEdit} />
        </SettingsFieldRow>

        <h3 className="font-semibold pt-4">Расписание</h3>
        <SettingsFieldRow label="Интервал сканирования, сек" hint="Чем меньше — тем быстрее реакция">
          <NumberInput value={draft.scanIntervalSeconds} onChange={(v) => set("scanIntervalSeconds", v)} step={10} disabled={!canEdit} />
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

function NumberInput({
  value,
  onChange,
  step = 1,
  disabled,
}: {
  value: number;
  onChange: (v: number) => void;
  step?: number;
  disabled?: boolean;
}) {
  return (
    <Input
      type="number"
      value={Number.isFinite(value) ? value : 0}
      step={step}
      onChange={(e) => onChange(parseFloat(e.target.value || "0"))}
      disabled={disabled}
      className="font-mono"
    />
  );
}

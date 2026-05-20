/**
 * Вкладка «Solana» — кошелёк, RPC, мейн-минты.
 */
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { settingsApi } from "./settings_api";
import { SettingsFieldRow } from "./settings_field_row";
import type { SolanaSettings } from "./settings_types";

export function SettingsSolanaTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, error, refresh } = useAsync(() => settingsApi.getSolana(), []);
  const [draft, setDraft] = useState<SolanaSettings | null>(null);
  const [pkDraft, setPkDraft] = useState("");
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
      await settingsApi.putSolana({
        rpcUrl: draft.rpcUrl,
        usdcMint: draft.usdcMint,
        solMint: draft.solMint,
        privateKey: pkDraft.trim() || undefined,
      });
      setPkDraft("");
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
        <CardTitle className="text-base">Solana</CardTitle>
      </CardHeader>
      <CardContent>
        <SettingsFieldRow label="RPC URL" hint="Лучше Helius/Alchemy. mainnet-beta — публичный, лимиты низкие">
          <Input
            value={draft.rpcUrl}
            onChange={(e) => setDraft({ ...draft, rpcUrl: e.target.value })}
            disabled={!canEdit}
          />
        </SettingsFieldRow>
        <SettingsFieldRow label="USDC mint">
          <Input
            value={draft.usdcMint}
            onChange={(e) => setDraft({ ...draft, usdcMint: e.target.value })}
            disabled={!canEdit}
          />
        </SettingsFieldRow>
        <SettingsFieldRow label="SOL mint">
          <Input
            value={draft.solMint}
            onChange={(e) => setDraft({ ...draft, solMint: e.target.value })}
            disabled={!canEdit}
          />
        </SettingsFieldRow>
        <SettingsFieldRow
          label="Приватный ключ (base58)"
          hint={
            draft.privateKeySet
              ? `Текущий: ${draft.privateKeyMasked}. Введите новый чтобы заменить.`
              : "Не задан — бот работает в DRY RUN"
          }
        >
          <Input
            type="password"
            value={pkDraft}
            onChange={(e) => setPkDraft(e.target.value)}
            placeholder={draft.privateKeySet ? "оставьте пустым чтобы не менять" : "5..."}
            disabled={!canEdit}
            className="font-mono"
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

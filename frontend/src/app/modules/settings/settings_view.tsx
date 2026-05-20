/**
 * Полный экран «Настройки» — 6 вкладок и кнопка применить (сохраняет снимок версии).
 */
import { useState } from "react";
import { CheckCircle } from "lucide-react";
import { toast } from "sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/app/components/ui/tabs";
import { Button } from "@/app/components/ui/button";
import { useAuth } from "@/app/modules/auth/auth_provider";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { settingsApi } from "./settings_api";
import { SettingsStrategyTab } from "./settings_strategy_tab";
import { SettingsAiTab } from "./settings_ai_tab";
import { SettingsSourcesTab } from "./settings_sources_tab";
import { SettingsNotifierTab } from "./settings_notifier_tab";
import { SettingsSolanaTab } from "./settings_solana_tab";
import { SettingsSystemTab } from "./settings_system_tab";

export function SettingsView() {
  const { user } = useAuth();
  const canEdit = user?.role === "admin";
  const [tab, setTab] = useState("strategy");
  const [applying, setApplying] = useState(false);

  const handleApply = async () => {
    setApplying(true);
    try {
      const res = await settingsApi.apply("Применено через UI");
      toast.success(`Снимок конфига v${res.versionNumber} сохранён`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Не удалось применить");
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="Настройки бота"
        description={
          canEdit
            ? "Изменения сразу пишутся в config.yaml. После критичных правок нужен перезапуск (вкладка «Управление»)."
            : "Просмотр настроек. Для редактирования нужны права администратора."
        }
        actions={
          canEdit && (
            <Button onClick={handleApply} disabled={applying}>
              <CheckCircle className="h-4 w-4 mr-2" />
              {applying ? "Сохранение…" : "Зафиксировать снимок"}
            </Button>
          )
        }
      />

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger value="strategy">Стратегия</TabsTrigger>
          <TabsTrigger value="ai">AI</TabsTrigger>
          <TabsTrigger value="sources">Источники</TabsTrigger>
          <TabsTrigger value="notifier">Telegram</TabsTrigger>
          <TabsTrigger value="solana">Solana</TabsTrigger>
          <TabsTrigger value="system">Системные</TabsTrigger>
        </TabsList>

        <TabsContent value="strategy" className="mt-6">
          <SettingsStrategyTab canEdit={canEdit} />
        </TabsContent>
        <TabsContent value="ai" className="mt-6">
          <SettingsAiTab canEdit={canEdit} />
        </TabsContent>
        <TabsContent value="sources" className="mt-6">
          <SettingsSourcesTab canEdit={canEdit} />
        </TabsContent>
        <TabsContent value="notifier" className="mt-6">
          <SettingsNotifierTab canEdit={canEdit} />
        </TabsContent>
        <TabsContent value="solana" className="mt-6">
          <SettingsSolanaTab canEdit={canEdit} />
        </TabsContent>
        <TabsContent value="system" className="mt-6">
          <SettingsSystemTab canEdit={canEdit} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

/**
 * Полный экран «Сделки»: вкладки «Открытые / История» + поиск + модалка деталей.
 */
import { useCallback, useState } from "react";
import { Card, CardContent } from "@/app/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/app/components/ui/tabs";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { Search, Download } from "lucide-react";
import { toast } from "sonner";
import { SharedSectionHeader } from "@/app/shared/components/shared_section_header";
import { SharedLoadingRows } from "@/app/shared/components/shared_loading_state";
import { SharedErrorState } from "@/app/shared/components/shared_error_state";
import { SharedConfirmDialog } from "@/app/shared/components/shared_confirm_dialog";
import { useAsync } from "@/app/shared/hooks/shared_use_async";
import { useDebounce } from "@/app/shared/hooks/shared_use_debounce";
import { useRealtime } from "@/app/shared/hooks/shared_use_realtime";
import { tradesApi } from "./trades_api";
import { TradesOpenTable } from "./trades_open_table";
import { TradesHistoryTable } from "./trades_history_table";
import { TradesDetailModal } from "./trades_detail_modal";

export function TradesView() {
  const [tab, setTab] = useState<"open" | "history">("open");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 300);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [closingId, setClosingId] = useState<string | null>(null);

  const open = useAsync(
    () => tradesApi.list({ status: "open", q: debouncedSearch || undefined, pageSize: 50 }),
    [debouncedSearch],
    { pollIntervalMs: 30_000 },
  );
  const history = useAsync(
    () => tradesApi.list({ status: "closed", q: debouncedSearch || undefined, pageSize: 50 }),
    [debouncedSearch],
  );

  // Реалтайм: при событиях по сделкам — рефрешим обе вкладки
  useRealtime("trades", useCallback(() => {
    void open.refresh();
    void history.refresh();
  }, [open, history]));

  async function handleClose(id: string) {
    try {
      await tradesApi.close(id);
      toast.success("Команда на закрытие отправлена боту");
      void open.refresh();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Не удалось закрыть позицию");
    }
  }

  async function handleExport() {
    try {
      const blob = await tradesApi.exportCsv();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `trades-${new Date().toISOString().slice(0, 10)}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Не удалось выгрузить CSV");
    }
  }

  return (
    <div className="space-y-6">
      <SharedSectionHeader
        title="Сделки"
        description="Открытые позиции и история закрытых сделок"
        actions={
          <Button variant="outline" size="sm" onClick={handleExport}>
            <Download className="h-4 w-4 mr-2" />
            Экспорт CSV
          </Button>
        }
      />

      <div className="relative max-w-md">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Поиск по символу или адресу"
          className="pl-9"
        />
      </div>

      <Tabs value={tab} onValueChange={(v) => setTab(v as "open" | "history")}>
        <TabsList>
          <TabsTrigger value="open">
            Открытые ({open.data?.total ?? 0})
          </TabsTrigger>
          <TabsTrigger value="history">
            История ({history.data?.total ?? 0})
          </TabsTrigger>
        </TabsList>

        <TabsContent value="open" className="mt-4">
          <Card>
            <CardContent className="p-4">
              {open.loading && !open.data ? (
                <SharedLoadingRows />
              ) : open.error ? (
                <SharedErrorState message={open.error.message} onRetry={open.refresh} />
              ) : (
                <TradesOpenTable
                  positions={open.data?.items ?? []}
                  onOpenDetail={(id) => setDetailId(id)}
                  onClose={(id) => setClosingId(id)}
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="history" className="mt-4">
          <Card>
            <CardContent className="p-4">
              {history.loading && !history.data ? (
                <SharedLoadingRows />
              ) : history.error ? (
                <SharedErrorState message={history.error.message} onRetry={history.refresh} />
              ) : (
                <TradesHistoryTable
                  positions={history.data?.items ?? []}
                  onOpenDetail={(id) => setDetailId(id)}
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <TradesDetailModal
        positionId={detailId}
        open={Boolean(detailId)}
        onOpenChange={(o) => !o && setDetailId(null)}
      />

      <SharedConfirmDialog
        open={Boolean(closingId)}
        onOpenChange={(o) => !o && setClosingId(null)}
        title="Закрыть позицию?"
        description="Бот выставит ордер на немедленный выход. Восстановить позицию будет нельзя."
        confirmLabel="Закрыть"
        destructive
        onConfirm={async () => {
          if (closingId) await handleClose(closingId);
          setClosingId(null);
        }}
      />
    </div>
  );
}

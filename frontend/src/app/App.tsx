import { useCallback, useEffect, useState } from "react";
import { ThemeProvider } from "./components/theme-provider";
import { Topbar } from "./components/layout/topbar";
import { Sidebar } from "./components/layout/sidebar";
import { Toaster } from "./components/ui/sonner";
import { AuthProvider } from "./modules/auth/auth_provider";
import { AuthRouteGuard } from "./modules/auth/auth_route_guard";
import { useHashRoute, type RouteId } from "./app_router";

import { DashboardView } from "./modules/dashboard/dashboard_view";
import { TradesView } from "./modules/trades/trades_view";
import { SignalsView } from "./modules/signals/signals_view";
import { SourcesView } from "./modules/sources/sources_view";
import { SettingsView } from "./modules/settings/settings_view";
import { SubscribersView } from "./modules/subscribers/subscribers_view";
import { LogsView } from "./modules/logs/logs_view";
import { ControlView } from "./modules/control/control_view";

import { useAsync } from "./shared/hooks/shared_use_async";
import { useRealtime } from "./shared/hooks/shared_use_realtime";
import { dashboardApi } from "./modules/dashboard/dashboard_api";
import { controlApi } from "./modules/control/control_api";

function viewFor(route: RouteId) {
  switch (route) {
    case "dashboard":
      return <DashboardView />;
    case "trades":
      return <TradesView />;
    case "signals":
      return <SignalsView />;
    case "sources":
      return <SourcesView />;
    case "settings":
      return <SettingsView />;
    case "subscribers":
      return <SubscribersView />;
    case "logs":
      return <LogsView />;
    case "control":
      return <ControlView />;
  }
}

function AuthedApp() {
  const [route, navigate] = useHashRoute();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Состояние бота для топбара. Поллим каждые 10 секунд + реалтайм-инвалидация.
  const status = useAsync(() => controlApi.status(), [], { pollIntervalMs: 10_000 });
  const kpi = useAsync(() => dashboardApi.getKpi(), [], { pollIntervalMs: 30_000 });
  useRealtime(
    "bot",
    useCallback(() => void status.refresh(), [status]),
  );
  useRealtime(
    "trades",
    useCallback(() => void kpi.refresh(), [kpi]),
  );

  // Меняем заголовок вкладки в зависимости от раздела
  useEffect(() => {
    const titles: Record<RouteId, string> = {
      dashboard: "Дашборд",
      trades: "Сделки",
      signals: "Сигналы",
      sources: "Источники",
      settings: "Настройки",
      subscribers: "Подписчики",
      logs: "Логи",
      control: "Управление",
    };
    document.title = `${titles[route]} • Crypto Sniper`;
  }, [route]);

  const botStatus =
    status.data?.state === "active"
      ? "active"
      : status.data?.state === "activating"
        ? "starting"
        : status.data?.state === "failed"
          ? "error"
          : "stopped";
  const isLive = false; // включится когда private_key реально задан и DRY RUN снят
  const sessionPnL = kpi.data?.totalPnlChange24hUsd ?? 0;

  return (
    <div className="h-screen w-full flex flex-col bg-background text-foreground">
      <Topbar
        botStatus={botStatus}
        tradeMode={isLive ? "live" : "dry-run"}
        sessionPnL={sessionPnL}
        onMenuClick={() => setMobileMenuOpen(true)}
      />

      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          currentView={route}
          onViewChange={(id) => navigate(id as RouteId)}
          mobileOpen={mobileMenuOpen}
          onMobileOpenChange={setMobileMenuOpen}
        />

        <main className="flex-1 overflow-auto">
          <div className="container mx-auto p-3 md:p-6 max-w-7xl">{viewFor(route)}</div>
        </main>
      </div>

      <Toaster />
    </div>
  );
}

export default function App() {
  return (
    <ThemeProvider defaultTheme="dark">
      <AuthProvider>
        <AuthRouteGuard>
          <AuthedApp />
        </AuthRouteGuard>
      </AuthProvider>
    </ThemeProvider>
  );
}

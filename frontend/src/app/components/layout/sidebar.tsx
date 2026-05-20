/**
 * Боковое меню навигации.
 *
 * На широких экранах (md+) — фиксированная колонка, видна всегда.
 * На узких — скрывается; открывается через `Sheet`-drawer из бургера в Topbar
 * (контролируется через переданный пропс `mobileOpen` / `onMobileOpenChange`).
 */
import {
  LayoutDashboard,
  TrendingUp,
  Zap,
  Database,
  Settings,
  Users,
  FileText,
  Power,
} from "lucide-react";
import { cn } from "../ui/utils";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "../ui/sheet";

interface SidebarProps {
  currentView: string;
  onViewChange: (view: string) => void;
  /** На мобиле — управление видимостью drawer-сайдбара. */
  mobileOpen?: boolean;
  onMobileOpenChange?: (open: boolean) => void;
}

const menuItems = [
  { id: "dashboard", icon: LayoutDashboard, label: "Дашборд" },
  { id: "trades", icon: TrendingUp, label: "Сделки" },
  { id: "signals", icon: Zap, label: "Сигналы" },
  { id: "sources", icon: Database, label: "Источники" },
  { id: "settings", icon: Settings, label: "Настройки" },
  { id: "subscribers", icon: Users, label: "Подписчики" },
  { id: "logs", icon: FileText, label: "Логи" },
  { id: "control", icon: Power, label: "Управление" },
];

function MenuList({
  currentView,
  onViewChange,
}: Pick<SidebarProps, "currentView" | "onViewChange">) {
  return (
    <nav className="flex-1 p-4 space-y-1">
      {menuItems.map((item) => {
        const Icon = item.icon;
        const isActive = currentView === item.id;
        return (
          <button
            key={item.id}
            onClick={() => onViewChange(item.id)}
            className={cn(
              "w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors",
              isActive
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            <Icon className="h-5 w-5" />
            <span>{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
}

export function Sidebar({
  currentView,
  onViewChange,
  mobileOpen = false,
  onMobileOpenChange,
}: SidebarProps) {
  return (
    <>
      {/* Desktop: всегда видимая колонка */}
      <aside className="hidden md:flex w-64 border-r border-border bg-card flex-col">
        <MenuList currentView={currentView} onViewChange={onViewChange} />
        <div className="p-4 border-t border-border text-xs text-muted-foreground">
          <span>Crypto Sniper</span>
        </div>
      </aside>

      {/* Mobile: drawer через Sheet */}
      <Sheet open={mobileOpen} onOpenChange={(o) => onMobileOpenChange?.(o)}>
        <SheetContent side="left" className="p-0 w-72 flex flex-col bg-card">
          <SheetHeader className="px-4 py-3 border-b border-border text-left">
            <SheetTitle>Навигация</SheetTitle>
          </SheetHeader>
          <MenuList
            currentView={currentView}
            onViewChange={(id) => {
              onViewChange(id);
              onMobileOpenChange?.(false);
            }}
          />
        </SheetContent>
      </Sheet>
    </>
  );
}

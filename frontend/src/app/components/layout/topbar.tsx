import { LogOut, Menu, Moon, Sun, User } from "lucide-react";
import { Button } from "../ui/button";
import { Badge } from "../ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "../ui/dropdown-menu";
import { useTheme } from "../theme-provider";
import { useAuth } from "../../modules/auth/auth_provider";

interface TopbarProps {
  botStatus: "active" | "starting" | "stopped" | "error";
  tradeMode: "live" | "dry-run";
  sessionPnL: number;
  /** На узких экранах открывает drawer-сайдбар. */
  onMenuClick?: () => void;
}

export function Topbar({ botStatus, tradeMode, sessionPnL, onMenuClick }: TopbarProps) {
  const { theme, setTheme } = useTheme();
  const { user, logout } = useAuth();

  const statusConfig = {
    active: { color: "bg-green-500", label: "Работает" },
    starting: { color: "bg-yellow-500", label: "Запускается" },
    stopped: { color: "bg-red-500", label: "Остановлен" },
    error: { color: "bg-red-600", label: "Ошибка" },
  };

  const status = statusConfig[botStatus];

  return (
    <div className="h-16 border-b border-border bg-card px-3 md:px-6 flex items-center justify-between gap-2">
      <div className="flex items-center gap-3 md:gap-6 min-w-0">
        {/* Бургер: только на мобиле */}
        <Button
          variant="ghost"
          size="icon"
          className="md:hidden shrink-0"
          onClick={onMenuClick}
          aria-label="Открыть меню"
        >
          <Menu className="h-5 w-5" />
        </Button>

        <h1 className="text-lg md:text-xl font-semibold tracking-tight truncate">
          Crypto Sniper
        </h1>

        {/* Статус бота — скрываем подпись на узких экранах */}
        <div className="hidden sm:flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${status.color}`} />
          <span className="text-sm text-muted-foreground">{status.label}</span>
        </div>

        <Badge
          variant={tradeMode === "live" ? "default" : "secondary"}
          className={
            tradeMode === "live"
              ? "bg-green-600 hover:bg-green-700 text-white shrink-0"
              : "bg-yellow-600 hover:bg-yellow-700 text-white shrink-0"
          }
        >
          {tradeMode === "live" ? "LIVE" : "DRY"}
        </Badge>
      </div>

      <div className="flex items-center gap-2 md:gap-4 shrink-0">
        <div
          className={`text-lg md:text-2xl font-mono font-bold ${
            sessionPnL >= 0 ? "text-green-500" : "text-red-500"
          }`}
        >
          {sessionPnL >= 0 ? "+" : ""}${sessionPnL.toFixed(2)}
        </div>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" className="gap-2 px-2">
              <User className="h-5 w-5" />
              <span className="text-sm hidden sm:inline">
                {user?.username ?? "—"}
              </span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48">
            <DropdownMenuItem onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
              {theme === "dark" ? <Sun className="mr-2 h-4 w-4" /> : <Moon className="mr-2 h-4 w-4" />}
              {theme === "dark" ? "Светлая тема" : "Тёмная тема"}
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="text-red-500" onClick={() => void logout()}>
              <LogOut className="mr-2 h-4 w-4" />
              Выход
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  );
}

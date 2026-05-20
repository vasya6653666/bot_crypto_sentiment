/**
 * Все эндпоинты API в одном месте.
 * Соответствуют разделу 5 BACKEND_ARCHITECTURE.md.
 */

const API_PREFIX = "/api/v1";

export const ApiEndpoints = {
  /** Авторизация. */
  auth: {
    login: `${API_PREFIX}/auth/login`,
    refresh: `${API_PREFIX}/auth/refresh`,
    logout: `${API_PREFIX}/auth/logout`,
    me: `${API_PREFIX}/auth/me`,
    changePassword: `${API_PREFIX}/auth/me/password`,
    telegramInit: `${API_PREFIX}/auth/telegram-init`,
    telegramVerify: `${API_PREFIX}/auth/telegram-verify`,
    twoFactorEnable: `${API_PREFIX}/auth/2fa/enable`,
    twoFactorVerify: `${API_PREFIX}/auth/2fa/verify`,
  },

  /** Дашборд. */
  dashboard: {
    kpi: `${API_PREFIX}/dashboard/kpi`,
    activeTrades: `${API_PREFIX}/dashboard/active-trades`,
    recentSignals: `${API_PREFIX}/dashboard/recent-signals`,
    pnlSeries: `${API_PREFIX}/dashboard/pnl-series`,
    actionDistribution: `${API_PREFIX}/dashboard/action-distribution`,
    sourcesStatus: `${API_PREFIX}/dashboard/sources-status`,
  },

  /** Сделки. */
  trades: {
    list: `${API_PREFIX}/trades`,
    detail: (id: string) => `${API_PREFIX}/trades/${id}`,
    events: (id: string) => `${API_PREFIX}/trades/${id}/events`,
    close: (id: string) => `${API_PREFIX}/trades/${id}/close`,
    export: `${API_PREFIX}/trades/export`,
  },

  /** AI-сигналы. */
  signals: {
    list: `${API_PREFIX}/signals`,
    detail: (id: string) => `${API_PREFIX}/signals/${id}`,
    test: `${API_PREFIX}/signals/test`,
  },

  /** Источники данных. */
  sources: {
    list: `${API_PREFIX}/sources`,
    pings: (name: string) => `${API_PREFIX}/sources/${name}/pings`,
    probe: (name: string) => `${API_PREFIX}/sources/${name}/probe`,
    dexscreenerRecent: `${API_PREFIX}/sources/dexscreener/recent-requests`,
    aiUsage: `${API_PREFIX}/sources/ai/usage`,
  },

  /** Настройки. */
  settings: {
    strategy: `${API_PREFIX}/settings/strategy`,
    ai: `${API_PREFIX}/settings/ai`,
    aiPrompt: `${API_PREFIX}/settings/ai/prompt`,
    aiPromptVersions: `${API_PREFIX}/settings/ai/prompt/versions`,
    aiPromptRollback: (versionId: string) =>
      `${API_PREFIX}/settings/ai/prompt/rollback/${versionId}`,
    sources: `${API_PREFIX}/settings/sources`,
    notifier: `${API_PREFIX}/settings/notifier`,
    notifierTest: `${API_PREFIX}/settings/notifier/test`,
    solana: `${API_PREFIX}/settings/solana`,
    system: `${API_PREFIX}/settings/system`,
    apply: `${API_PREFIX}/settings/apply`,
  },

  /** Подписчики Telegram. */
  subscribers: {
    list: `${API_PREFIX}/subscribers`,
    detail: (chatId: number) => `${API_PREFIX}/subscribers/${chatId}`,
    broadcast: `${API_PREFIX}/subscribers/broadcast`,
    broadcastDetail: (id: string) => `${API_PREFIX}/subscribers/broadcast/${id}`,
    stats: `${API_PREFIX}/subscribers/stats`,
  },

  /** Логи. */
  logs: {
    list: `${API_PREFIX}/logs`,
    download: `${API_PREFIX}/logs/download`,
    stream: `${API_PREFIX}/logs/stream`, // WebSocket
  },

  /** Управление сервисом. */
  control: {
    status: `${API_PREFIX}/control/status`,
    start: `${API_PREFIX}/control/start`,
    stop: `${API_PREFIX}/control/stop`,
    restart: `${API_PREFIX}/control/restart`,
    gitPull: `${API_PREFIX}/control/git-pull`,
    gitStatus: `${API_PREFIX}/control/git-status`,
    health: `${API_PREFIX}/control/health`,
    actions: `${API_PREFIX}/control/actions`,
  },

  /** Realtime WebSocket. */
  realtime: {
    ws: `${API_PREFIX}/ws`,
  },

  /** Health (без авторизации). */
  health: {
    live: `${API_PREFIX}/health/live`,
    ready: `${API_PREFIX}/health/ready`,
  },
} as const;

/**
 * Базовый URL API. По умолчанию относительный (тот же origin),
 * можно переопределить через переменную окружения VITE_API_BASE_URL.
 */
export function getApiBaseUrl(): string {
  return import.meta.env.VITE_API_BASE_URL || "";
}

/** Преобразует относительный путь в WebSocket-URL. */
export function toWsUrl(path: string): string {
  const base = getApiBaseUrl();
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  if (base) {
    const url = new URL(base);
    return `${url.protocol === "https:" ? "wss:" : "ws:"}//${url.host}${path}`;
  }
  return `${protocol}//${window.location.host}${path}`;
}

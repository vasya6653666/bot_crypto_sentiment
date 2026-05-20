/** DTO домена logs. */

export type LogUnit = "bot" | "api";
export type LogPriority = "debug" | "info" | "notice" | "warning" | "error" | "critical";

export interface LogEntry {
  timestamp: string;
  level: string;
  message: string;
  unit: string;
  raw?: string | null;
}

export interface LogsPage {
  items: LogEntry[];
  hasMore: boolean;
}

export interface LogsQuery {
  unit?: LogUnit;
  since?: string;
  until?: string;
  priority?: LogPriority;
  q?: string;
  limit?: number;
}

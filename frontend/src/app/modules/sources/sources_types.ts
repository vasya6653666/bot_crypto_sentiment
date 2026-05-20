/**
 * DTO домена sources. Соответствует backend/app/modules/sources/sources_schemas.py.
 */

export type SourceName =
  | "dexscreener"
  | "pumpfun"
  | "telegram_parser"
  | "reddit"
  | "ai_proxy"
  | "solana_rpc";

export type SourceStatus = "online" | "offline" | "disabled" | "unknown";

export interface SourceItem {
  name: SourceName;
  enabled: boolean;
  status: SourceStatus;
  lastOkAt: string | null;
  lastErrorAt: string | null;
  lastError: string | null;
  lastLatencyMs: number | null;
  successRate15m: number | null;
  pingsTotal15m: number;
  pingsFailed15m: number;
}

export interface SourcePingPoint {
  timestamp: string;
  isOk: boolean;
  latencyMs: number | null;
  statusCode: number | null;
  errorMessage: string | null;
}

export interface SourcePingsResponse {
  items: SourcePingPoint[];
}

export interface SourceProbeResponse {
  name: string;
  isOk: boolean;
  latencyMs: number | null;
  statusCode: number | null;
  errorMessage: string | null;
  checkedAt: string;
}

export interface AiUsageDay {
  day: string;
  requestsTotal: number;
  requestsFailed: number;
  tokensConsumed: number | null;
  costUsd: number | null;
}

export interface AiUsageResponse {
  days: AiUsageDay[];
  requestsTotal: number;
  requestsFailed: number;
  tokensConsumed: number;
  costUsd: number;
}

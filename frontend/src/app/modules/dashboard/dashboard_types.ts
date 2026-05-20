/**
 * DTO домена dashboard. Зеркало схем backend/app/modules/dashboard/dashboard_schemas.py.
 */

export type DashboardRange = "24h" | "7d" | "30d" | "all";

export interface DashboardKpiResponse {
  totalPnlUsd: number;
  totalPnlChange24hUsd: number;
  winRatePercent: number;
  winRateWindowSize: number;
  openPositions: number;
  maxConcurrentPositions: number;
  usedBudgetUsd: number;
  totalBudgetUsd: number;
}

export interface DashboardActiveTrade {
  id: string;
  tokenSymbol: string;
  tokenAddress: string;
  entryPriceUsd: number;
  currentPriceUsd: number;
  pnlUsd: number;
  pnlPercent: number;
  partialTpTaken: boolean;
  isDryRun: boolean;
  openedAt: string;
}

export interface DashboardRecentSignal {
  id: string;
  analyzedAt: string;
  tokenSymbol: string;
  tokenAddress: string;
  action: "BUY" | "WATCH" | "SKIP";
  score: number;
  confidence: number;
  riskLevel: "LOW" | "MEDIUM" | "HIGH" | "EXTREME";
  scamProbability: number;
  reasoning: string;
  botDecision:
    | "BUY_EXECUTED"
    | "SKIP_BY_FILTER"
    | "SKIP_BY_BUDGET"
    | "SKIP_BY_COOLDOWN"
    | "SKIP_BY_AI";
}

export interface DashboardPnlPoint {
  time: string;
  pnlUsd: number;
}

export interface DashboardActionDistribution {
  action: "BUY" | "WATCH" | "SKIP";
  count: number;
  percentage: number;
}

export interface DashboardSourceStatus {
  name: string;
  status: "online" | "offline" | "disabled" | "unknown";
  metric: string;
  lastOkAt: string | null;
  lastError: string | null;
}

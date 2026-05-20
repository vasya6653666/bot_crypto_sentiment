/** Типы домена «AI-сигналы». */
export type SignalAction = "BUY" | "WATCH" | "SKIP";
export type SignalRiskLevel = "LOW" | "MEDIUM" | "HIGH" | "EXTREME";
export type SignalBotDecision =
  | "BUY_EXECUTED"
  | "SKIP_BY_FILTER"
  | "SKIP_BY_BUDGET"
  | "SKIP_BY_COOLDOWN"
  | "SKIP_BY_AI";

export interface SignalSummary {
  id: string;
  analyzedAt: string;
  tokenAddress: string;
  tokenSymbol: string;
  tokenAgeMinutes: number;
  action: SignalAction;
  score: number;
  confidence: number;
  riskLevel: SignalRiskLevel;
  scamProbability: number;
  reasoning: string;
  botDecision: SignalBotDecision;
  botDecisionReason?: string;
  finalPnlUsd?: number;
}

export interface SignalDetail extends SignalSummary {
  redFlags: string[];
  greenFlags: string[];
  rawResponse: Record<string, unknown>;
  promptVersionId?: string;
  snapshot: {
    liquidityUsd: number;
    volume5mUsd: number;
    volume1hUsd: number;
    volume24hUsd: number;
    txns5mBuys: number;
    txns5mSells: number;
    txns24hBuys: number;
    txns24hSells: number;
    buySellRatio24h: number;
    holdersCount?: number;
    priceChange5m: number;
    priceChange1h: number;
    priceChange24h: number;
    pairCreatedAt: string;
    mentionsTelegram: number;
    mentionsReddit: number;
  };
}

export interface SignalsListFilter {
  action?: SignalAction[];
  scoreMin?: number;
  scoreMax?: number;
  risk?: SignalRiskLevel[];
  q?: string;
  from?: string;
  to?: string;
  page?: number;
  pageSize?: number;
}

export interface SignalsTestRequest {
  tokenAddress: string;
}

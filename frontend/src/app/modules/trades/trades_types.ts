/**
 * Типы домена «Сделки». Соответствуют таблицам trades_positions и trades_events.
 */

export type TradeStatus =
  | "open"
  | "closed_tp"
  | "closed_sl"
  | "closed_trailing"
  | "closed_manual"
  | "failed";

export type TradeEventType =
  | "entry"
  | "partial_tp"
  | "take_profit"
  | "stop_loss"
  | "trailing_stop"
  | "manual_close"
  | "price_update";

export interface TradePosition {
  id: string;
  tokenAddress: string;
  tokenSymbol: string;
  tokenName?: string;
  pairAddress?: string;
  entryPriceUsd: number;
  currentPriceUsd: number;
  highestPriceUsd: number;
  entryAmountUsd: number;
  entryTokenAmount: number;
  tokensRemaining: number;
  partialTpTaken: boolean;
  realizedPnlUsd: number;
  unrealizedPnlUsd: number;
  pnlPercent: number;
  drawdownFromPeakPercent: number;
  status: TradeStatus;
  exitReason?: string;
  entrySignalId?: string;
  entryTxSignature?: string;
  exitTxSignature?: string;
  isDryRun: boolean;
  openedAt: string;
  closedAt?: string;
  exitPriceUsd?: number;
}

export interface TradeEvent {
  id: string;
  positionId: string;
  type: TradeEventType;
  priceUsd: number;
  amountToken?: number;
  amountUsd?: number;
  pnlUsd?: number;
  txSignature?: string;
  payload?: Record<string, unknown>;
  createdAt: string;
}

export interface TradesListFilter {
  status?: "open" | "closed";
  q?: string;
  sort?: string;
  page?: number;
  pageSize?: number;
}

export interface TradeDetail {
  position: TradePosition;
  events: TradeEvent[];
  signal?: {
    id: string;
    score: number;
    confidence: number;
    riskLevel: string;
    scamProbability: number;
    reasoning: string;
    redFlags: string[];
    greenFlags: string[];
  };
}

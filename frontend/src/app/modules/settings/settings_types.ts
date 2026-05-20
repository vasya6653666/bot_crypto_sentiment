/** DTO домена settings. Соответствует backend/app/modules/settings/settings_schemas.py. */

export interface StrategySettings {
  maxPositionUsd: number;
  totalBudgetUsd: number;
  takeProfitMultiplier: number;
  stopLossPercent: number;
  maxConcurrentPositions: number;
  dailyLossLimitUsd: number;
  cooldownSeconds: number;
  slippageBps: number;
  minLiquidityUsd: number;
  minVolume24hUsd: number;
  maxTokenAgeHours: number;
  minBuySellRatio: number;
  minHolders: number;
  scanIntervalSeconds: number;
}

export interface AiSettings {
  baseUrl: string | null;
  model: string;
  maxTokens: number;
  minScoreToBuy: number;
  minConfidence: number;
  maxScamProbability: number;
  blockExtremeRisk: boolean;
  apiKeySet: boolean;
  apiKeyMasked: string | null;
}

export interface AiSettingsUpdate {
  baseUrl?: string | null;
  model?: string;
  maxTokens?: number;
  minScoreToBuy?: number;
  minConfidence?: number;
  maxScamProbability?: number;
  blockExtremeRisk?: boolean;
  apiKey?: string;
}

export interface TelegramScraperSettings {
  enabled: boolean;
  apiId: number | null;
  apiHashSet: boolean;
  sessionName: string | null;
  channels: string[];
}

export interface RedditSettings {
  enabled: boolean;
  clientId: string | null;
  clientSecretSet: boolean;
  subreddits: string[];
  limitPerSubreddit: number;
}

export interface PumpfunSettings {
  enabled: boolean;
  minMarketCapUsd: number;
  maxAgeHours: number;
  limit: number;
}

export interface SourcesSettings {
  telegram: TelegramScraperSettings;
  reddit: RedditSettings;
  pumpfun: PumpfunSettings;
}

export interface SourcesUpdate {
  telegram?: Partial<TelegramScraperSettings & { apiHash: string }>;
  reddit?: Partial<RedditSettings & { clientSecret: string }>;
  pumpfun?: Partial<PumpfunSettings>;
}

export interface NotifierSettings {
  enabled: boolean;
  botTokenSet: boolean;
  botTokenMasked: string | null;
  adminChatId: number | null;
}

export interface NotifierUpdate {
  enabled?: boolean;
  botToken?: string;
  adminChatId?: number | null;
}

export interface SolanaSettings {
  rpcUrl: string;
  usdcMint: string;
  solMint: string;
  privateKeySet: boolean;
  privateKeyMasked: string | null;
}

export interface SolanaUpdate {
  rpcUrl?: string;
  usdcMint?: string;
  solMint?: string;
  privateKey?: string;
}

export interface SystemSettings {
  logLevel: string;
  scanIntervalSeconds: number;
}

export interface SystemUpdate {
  logLevel?: string;
  scanIntervalSeconds?: number;
}

export interface AiPrompt {
  versionId: string | null;
  versionNumber: number | null;
  systemPrompt: string;
  userPromptTemplate: string | null;
  modelName: string | null;
  isActive: boolean;
  createdAt: string | null;
}

export interface AiPromptUpdate {
  systemPrompt: string;
  userPromptTemplate?: string;
  modelName?: string;
}

export interface ApplyResponse {
  versionNumber: number;
  needsRestart: boolean;
  restarted: boolean;
}

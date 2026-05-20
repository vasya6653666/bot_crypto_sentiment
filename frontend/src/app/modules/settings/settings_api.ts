/** API-вызовы домена settings. */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type {
  AiPrompt,
  AiPromptUpdate,
  AiSettings,
  AiSettingsUpdate,
  ApplyResponse,
  NotifierSettings,
  NotifierUpdate,
  SolanaSettings,
  SolanaUpdate,
  SourcesSettings,
  SourcesUpdate,
  StrategySettings,
  SystemSettings,
  SystemUpdate,
} from "./settings_types";

export const settingsApi = {
  getStrategy: () => apiHttpClient.get<StrategySettings>(ApiEndpoints.settings.strategy),
  putStrategy: (payload: StrategySettings) =>
    apiHttpClient.put<StrategySettings>(ApiEndpoints.settings.strategy, payload),

  getAi: () => apiHttpClient.get<AiSettings>(ApiEndpoints.settings.ai),
  putAi: (payload: AiSettingsUpdate) =>
    apiHttpClient.put<AiSettings>(ApiEndpoints.settings.ai, payload),

  getPrompt: () => apiHttpClient.get<AiPrompt>(ApiEndpoints.settings.aiPrompt),
  putPrompt: (payload: AiPromptUpdate) =>
    apiHttpClient.put<AiPrompt>(ApiEndpoints.settings.aiPrompt, payload),
  listPrompts: () => apiHttpClient.get<AiPrompt[]>(ApiEndpoints.settings.aiPromptVersions),
  rollbackPrompt: (versionId: string) =>
    apiHttpClient.post<AiPrompt>(ApiEndpoints.settings.aiPromptRollback(versionId)),

  getSources: () => apiHttpClient.get<SourcesSettings>(ApiEndpoints.settings.sources),
  putSources: (payload: SourcesUpdate) =>
    apiHttpClient.put<SourcesSettings>(ApiEndpoints.settings.sources, payload),

  getNotifier: () => apiHttpClient.get<NotifierSettings>(ApiEndpoints.settings.notifier),
  putNotifier: (payload: NotifierUpdate) =>
    apiHttpClient.put<NotifierSettings>(ApiEndpoints.settings.notifier, payload),
  testNotifier: (chatId: number, text?: string) =>
    apiHttpClient.post<{ ok: boolean; errorCode: string | null; errorMessage: string | null }>(
      ApiEndpoints.settings.notifierTest,
      { chatId, text },
    ),

  getSolana: () => apiHttpClient.get<SolanaSettings>(ApiEndpoints.settings.solana),
  putSolana: (payload: SolanaUpdate) =>
    apiHttpClient.put<SolanaSettings>(ApiEndpoints.settings.solana, payload),

  getSystem: () => apiHttpClient.get<SystemSettings>(ApiEndpoints.settings.system),
  putSystem: (payload: SystemUpdate) =>
    apiHttpClient.put<SystemSettings>(ApiEndpoints.settings.system, payload),

  apply: (comment?: string) =>
    apiHttpClient.post<ApplyResponse>(ApiEndpoints.settings.apply, { comment }),
};

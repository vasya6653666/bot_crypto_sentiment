/**
 * API-вызовы домена sources.
 */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type {
  AiUsageResponse,
  SourceItem,
  SourcePingsResponse,
  SourceProbeResponse,
} from "./sources_types";

export const sourcesApi = {
  list: () => apiHttpClient.get<SourceItem[]>(ApiEndpoints.sources.list),

  pings: (name: string, minutes = 60, limit = 200) =>
    apiHttpClient.get<SourcePingsResponse>(ApiEndpoints.sources.pings(name), {
      query: { minutes, limit },
    }),

  probe: (name: string) =>
    apiHttpClient.post<SourceProbeResponse>(ApiEndpoints.sources.probe(name)),

  aiUsage: (days = 7) =>
    apiHttpClient.get<AiUsageResponse>(ApiEndpoints.sources.aiUsage, {
      query: { days },
    }),
};

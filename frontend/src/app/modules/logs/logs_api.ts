/** API-вызовы домена logs. */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints, getApiBaseUrl } from "@/app/shared/api/api_endpoints";
import { authTokenStorage } from "@/app/modules/auth/auth_token_storage";
import type { LogsPage, LogsQuery } from "./logs_types";

export const logsApi = {
  list: (query: LogsQuery) =>
    apiHttpClient.get<LogsPage>(ApiEndpoints.logs.list, {
      query: {
        unit: query.unit,
        since: query.since,
        until: query.until,
        priority: query.priority,
        q: query.q,
        limit: query.limit,
      },
    }),

  /** Скачивание журнала в виде Blob. */
  download: async (query: Omit<LogsQuery, "limit">) => {
    const params = new URLSearchParams();
    if (query.unit) params.set("unit", query.unit);
    if (query.since) params.set("since", query.since);
    if (query.until) params.set("until", query.until);
    if (query.priority) params.set("priority", query.priority);
    const url = `${getApiBaseUrl()}${ApiEndpoints.logs.download}?${params.toString()}`;
    const token = authTokenStorage.getAccessToken();
    const resp = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.blob();
  },
};

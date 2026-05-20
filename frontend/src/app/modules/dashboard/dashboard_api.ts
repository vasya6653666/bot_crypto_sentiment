/**
 * API-вызовы домена dashboard.
 */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type {
  DashboardActionDistribution,
  DashboardActiveTrade,
  DashboardKpiResponse,
  DashboardPnlPoint,
  DashboardRange,
  DashboardRecentSignal,
  DashboardSourceStatus,
} from "./dashboard_types";

export const dashboardApi = {
  getKpi: () => apiHttpClient.get<DashboardKpiResponse>(ApiEndpoints.dashboard.kpi),

  getActiveTrades: (limit = 10) =>
    apiHttpClient.get<DashboardActiveTrade[]>(ApiEndpoints.dashboard.activeTrades, {
      query: { limit },
    }),

  getRecentSignals: (limit = 10) =>
    apiHttpClient.get<DashboardRecentSignal[]>(ApiEndpoints.dashboard.recentSignals, {
      query: { limit },
    }),

  getPnlSeries: (range: DashboardRange = "24h") =>
    apiHttpClient.get<DashboardPnlPoint[]>(ApiEndpoints.dashboard.pnlSeries, {
      query: { range },
    }),

  getActionDistribution: (range: DashboardRange = "24h") =>
    apiHttpClient.get<DashboardActionDistribution[]>(ApiEndpoints.dashboard.actionDistribution, {
      query: { range },
    }),

  getSourcesStatus: () =>
    apiHttpClient.get<DashboardSourceStatus[]>(ApiEndpoints.dashboard.sourcesStatus),
};

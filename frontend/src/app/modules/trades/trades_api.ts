import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type { Page } from "@/app/shared/api/api_types";
import type { TradeDetail, TradePosition, TradesListFilter } from "./trades_types";

export const tradesApi = {
  list(filter: TradesListFilter = {}) {
    return apiHttpClient.get<Page<TradePosition>>(ApiEndpoints.trades.list, {
      query: {
        status: filter.status,
        q: filter.q,
        sort: filter.sort,
        page: filter.page,
        pageSize: filter.pageSize,
      },
    });
  },

  detail(id: string) {
    return apiHttpClient.get<TradeDetail>(ApiEndpoints.trades.detail(id));
  },

  close(id: string) {
    return apiHttpClient.post<TradePosition>(ApiEndpoints.trades.close(id));
  },

  exportCsv(params: { from?: string; to?: string; status?: string } = {}) {
    return apiHttpClient.get<Blob>(ApiEndpoints.trades.export, {
      query: params,
      headers: { Accept: "text/csv" },
    });
  },
};

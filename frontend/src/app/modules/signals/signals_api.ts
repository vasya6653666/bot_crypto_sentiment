import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type { Page } from "@/app/shared/api/api_types";
import type {
  SignalDetail,
  SignalSummary,
  SignalsListFilter,
  SignalsTestRequest,
} from "./signals_types";

export const signalsApi = {
  list(filter: SignalsListFilter = {}) {
    return apiHttpClient.get<Page<SignalSummary>>(ApiEndpoints.signals.list, {
      query: {
        action: filter.action?.join(","),
        score_min: filter.scoreMin,
        score_max: filter.scoreMax,
        risk: filter.risk?.join(","),
        q: filter.q,
        from: filter.from,
        to: filter.to,
        page: filter.page,
        pageSize: filter.pageSize,
      },
    });
  },

  detail(id: string) {
    return apiHttpClient.get<SignalDetail>(ApiEndpoints.signals.detail(id));
  },

  test(payload: SignalsTestRequest) {
    return apiHttpClient.post<SignalDetail>(ApiEndpoints.signals.test, payload);
  },
};

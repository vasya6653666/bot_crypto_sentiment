/** API-вызовы домена subscribers. */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type {
  Broadcast,
  BroadcastDetail,
  Subscriber,
  SubscriberPatch,
  SubscribersPage,
  SubscribersStats,
} from "./subscribers_types";

export const subscribersApi = {
  list: (params: { q?: string; onlyActive?: boolean; page?: number; pageSize?: number }) =>
    apiHttpClient.get<SubscribersPage>(ApiEndpoints.subscribers.list, {
      query: {
        q: params.q,
        onlyActive: params.onlyActive,
        page: params.page,
        pageSize: params.pageSize,
      },
    }),

  stats: () => apiHttpClient.get<SubscribersStats>(ApiEndpoints.subscribers.stats),

  patch: (chatId: number, payload: SubscriberPatch) =>
    apiHttpClient.patch<Subscriber>(ApiEndpoints.subscribers.detail(chatId), payload),

  remove: (chatId: number) =>
    apiHttpClient.delete<void>(ApiEndpoints.subscribers.detail(chatId)),

  broadcast: (text: string, onlyAdmins: boolean) =>
    apiHttpClient.post<Broadcast>(ApiEndpoints.subscribers.broadcast, {
      text,
      onlyAdmins,
    }),

  getBroadcast: (id: string) =>
    apiHttpClient.get<BroadcastDetail>(ApiEndpoints.subscribers.broadcastDetail(id)),
};

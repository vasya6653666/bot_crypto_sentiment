/** API-вызовы домена control. */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type {
  GitStatus,
  HealthResponse,
  ServiceActionLog,
  ServiceActionResponse,
  ServiceStatus,
} from "./control_types";

export const controlApi = {
  status: () => apiHttpClient.get<ServiceStatus>(ApiEndpoints.control.status),
  health: () => apiHttpClient.get<HealthResponse>(ApiEndpoints.control.health),
  gitStatus: () => apiHttpClient.get<GitStatus>(ApiEndpoints.control.gitStatus),
  actions: () => apiHttpClient.get<ServiceActionLog[]>(ApiEndpoints.control.actions),

  start: () => apiHttpClient.post<ServiceActionResponse>(ApiEndpoints.control.start),
  stop: () => apiHttpClient.post<ServiceActionResponse>(ApiEndpoints.control.stop),
  restart: () => apiHttpClient.post<ServiceActionResponse>(ApiEndpoints.control.restart),
  gitPull: () => apiHttpClient.post<ServiceActionResponse>(ApiEndpoints.control.gitPull),
};

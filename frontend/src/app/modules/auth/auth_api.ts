/**
 * Сетевой слой авторизации. Никаких React-зависимостей — только запросы.
 */
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import { ApiEndpoints } from "@/app/shared/api/api_endpoints";
import type { LoginRequest, LoginResponse, RefreshResponse, AuthUser } from "./auth_types";

export const authApi = {
  async login(payload: LoginRequest): Promise<LoginResponse> {
    return apiHttpClient.post<LoginResponse>(ApiEndpoints.auth.login, payload, {
      skipAuthRefresh: true,
    });
  },

  async refresh(refreshToken: string): Promise<RefreshResponse> {
    return apiHttpClient.post<RefreshResponse>(
      ApiEndpoints.auth.refresh,
      { refreshToken },
      { skipAuthRefresh: true },
    );
  },

  async logout(): Promise<void> {
    return apiHttpClient.post<void>(ApiEndpoints.auth.logout);
  },

  async me(): Promise<AuthUser> {
    return apiHttpClient.get<AuthUser>(ApiEndpoints.auth.me);
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    return apiHttpClient.post<void>(ApiEndpoints.auth.changePassword, {
      currentPassword,
      newPassword,
    });
  },
};

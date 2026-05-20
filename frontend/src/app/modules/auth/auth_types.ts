import type { AuthTokens } from "@/app/shared/api/api_types";

/** Роль пользователя на UI. На бэке могут быть и другие — мы их трактуем как "operator". */
export type AuthRole = "admin" | "operator" | "readonly";

export interface AuthUser {
  id: string;
  username: string;
  email?: string;
  role: AuthRole;
  telegramId?: number;
  telegramUsername?: string;
  twoFactorEnabled: boolean;
  lastLoginAt?: string;
}

export interface LoginRequest {
  username: string;
  password: string;
  totpCode?: string;
}

export interface LoginResponse {
  accessToken: string;
  refreshToken: string;
  expiresIn: number; // секунды
  user: AuthUser;
}

export interface RefreshResponse {
  accessToken: string;
  refreshToken: string;
  expiresIn: number;
}

export interface AuthSession extends AuthTokens {
  user: AuthUser;
}

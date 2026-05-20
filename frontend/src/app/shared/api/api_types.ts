/**
 * Общие типы API-слоя.
 * Используются всеми доменами для согласованной работы со списками, ошибками и токенами.
 */

/** Параметры пагинации, отправляются как query-string. */
export interface PageParams {
  page?: number;
  pageSize?: number;
  sort?: string; // например "-created_at"
}

/** Стандартный ответ со списком. */
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

/** Стандартный ответ при ошибке от бэка. */
export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

/** Параметры авторизации, которые есть у каждого приватного запроса. */
export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
  expiresAt: number; // unix ms
}

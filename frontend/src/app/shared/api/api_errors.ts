/**
 * Доменные ошибки API.
 * Бросаются клиентом и ловятся в UI для показа toast'ов / inline-ошибок.
 */
import type { ApiErrorPayload } from "./api_types";

export class ApiError extends Error {
  /** HTTP-статус. */
  readonly status: number;
  /** Стандартизированный код ошибки (например "auth.invalid_credentials"). */
  readonly code: string;
  /** Доп.детали из ответа сервера. */
  readonly details?: Record<string, unknown>;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message || `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.code = payload.code || "unknown";
    this.details = payload.details;
  }
}

/** Истекла авторизация. UI должен попытаться обновить токен. */
export class UnauthorizedError extends ApiError {}

/** Сетевые проблемы (таймаут, DNS и т.п.) — не наш код от бэка. */
export class NetworkError extends Error {
  constructor(message = "Сеть недоступна") {
    super(message);
    this.name = "NetworkError";
  }
}

/**
 * Тонкий HTTP-клиент поверх fetch.
 * - Добавляет JWT в Authorization.
 * - Сериализует JSON и парсит ответ.
 * - Бросает типизированные исключения (ApiError / UnauthorizedError / NetworkError).
 * - Делегирует обновление токена через onUnauthorized callback (его задаёт AuthProvider).
 *
 * Сам по себе клиент не знает про auth state — это даёт независимость от React.
 */
import { ApiError, NetworkError, UnauthorizedError } from "./api_errors";
import type { ApiErrorPayload } from "./api_types";
import { getApiBaseUrl } from "./api_endpoints";

type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined | null>;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  /** Если true, не дёргать onUnauthorized при 401 (например, сам refresh-запрос). */
  skipAuthRefresh?: boolean;
}

type TokenProvider = () => string | null;
type UnauthorizedHandler = () => Promise<string | null>;

class ApiHttpClient {
  private getAccessToken: TokenProvider = () => null;
  private onUnauthorized: UnauthorizedHandler = async () => null;

  /** Устанавливает функцию получения токена. Вызывается один раз из AuthProvider. */
  configure(opts: { getAccessToken: TokenProvider; onUnauthorized: UnauthorizedHandler }) {
    this.getAccessToken = opts.getAccessToken;
    this.onUnauthorized = opts.onUnauthorized;
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    return this.executeWithRetry<T>(path, options, false);
  }

  // — Сахар по методам —
  async get<T>(path: string, opts?: Omit<RequestOptions, "method" | "body">) {
    return this.request<T>(path, { ...opts, method: "GET" });
  }
  async post<T>(path: string, body?: unknown, opts?: Omit<RequestOptions, "method">) {
    return this.request<T>(path, { ...opts, method: "POST", body });
  }
  async put<T>(path: string, body?: unknown, opts?: Omit<RequestOptions, "method">) {
    return this.request<T>(path, { ...opts, method: "PUT", body });
  }
  async patch<T>(path: string, body?: unknown, opts?: Omit<RequestOptions, "method">) {
    return this.request<T>(path, { ...opts, method: "PATCH", body });
  }
  async delete<T>(path: string, opts?: Omit<RequestOptions, "method" | "body">) {
    return this.request<T>(path, { ...opts, method: "DELETE" });
  }

  /**
   * Выполняет запрос; при 401 пытается обновить токен через onUnauthorized
   * и повторяет запрос ровно один раз.
   */
  private async executeWithRetry<T>(
    path: string,
    options: RequestOptions,
    isRetry: boolean,
  ): Promise<T> {
    const url = this.buildUrl(path, options.query);
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(options.headers ?? {}),
    };

    const token = this.getAccessToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;

    let response: Response;
    try {
      response = await fetch(url, {
        method: options.method ?? "GET",
        headers,
        body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
        signal: options.signal,
        credentials: "include",
      });
    } catch (e) {
      throw new NetworkError((e as Error)?.message);
    }

    // 204 — без тела
    if (response.status === 204) return undefined as T;

    // 401 — пробуем обновить токен и повторить
    if (response.status === 401 && !options.skipAuthRefresh && !isRetry) {
      const newToken = await this.onUnauthorized();
      if (newToken) {
        return this.executeWithRetry<T>(path, options, true);
      }
      // токен не удалось обновить — выкидываем ошибку
      throw new UnauthorizedError(401, await this.parseErrorPayload(response));
    }

    if (!response.ok) {
      throw new ApiError(response.status, await this.parseErrorPayload(response));
    }

    // ответ может быть текстом, blob или json
    const contentType = response.headers.get("content-type") ?? "";
    if (contentType.includes("application/json")) {
      return (await response.json()) as T;
    }
    if (contentType.startsWith("text/")) {
      return (await response.text()) as unknown as T;
    }
    return (await response.blob()) as unknown as T;
  }

  private buildUrl(
    path: string,
    query?: Record<string, string | number | boolean | undefined | null>,
  ): string {
    const base = getApiBaseUrl();
    const url = new URL(`${base}${path}`, window.location.origin);
    if (query) {
      for (const [key, value] of Object.entries(query)) {
        if (value === undefined || value === null) continue;
        url.searchParams.set(key, String(value));
      }
    }
    // если base пустой — берём только path+query
    return base ? url.toString() : `${url.pathname}${url.search}`;
  }

  private async parseErrorPayload(response: Response): Promise<ApiErrorPayload> {
    try {
      const json = (await response.json()) as Partial<ApiErrorPayload>;
      return {
        code: json.code ?? `http_${response.status}`,
        message: json.message ?? response.statusText,
        details: json.details,
      };
    } catch {
      return {
        code: `http_${response.status}`,
        message: response.statusText || "Ошибка запроса",
      };
    }
  }
}

/** Единственный экземпляр клиента на всё приложение. */
export const apiHttpClient = new ApiHttpClient();

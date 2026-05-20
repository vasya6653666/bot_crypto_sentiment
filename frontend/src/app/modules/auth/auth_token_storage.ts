/**
 * Хранилище JWT в localStorage.
 * Дополнительно подписывает изменения, чтобы api_http_client мог получить актуальный токен.
 */
import type { AuthSession } from "./auth_types";

const STORAGE_KEY = "crypto_sniper_auth_v1";

interface StoredAuth {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  user: AuthSession["user"];
}

class AuthTokenStorage {
  private cache: StoredAuth | null = null;

  load(): StoredAuth | null {
    if (this.cache) return this.cache;
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      this.cache = JSON.parse(raw) as StoredAuth;
      return this.cache;
    } catch {
      return null;
    }
  }

  save(session: AuthSession) {
    const stored: StoredAuth = {
      accessToken: session.accessToken,
      refreshToken: session.refreshToken,
      expiresAt: session.expiresAt,
      user: session.user,
    };
    this.cache = stored;
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
  }

  clear() {
    this.cache = null;
    window.localStorage.removeItem(STORAGE_KEY);
  }

  getAccessToken(): string | null {
    return this.load()?.accessToken ?? null;
  }

  getRefreshToken(): string | null {
    return this.load()?.refreshToken ?? null;
  }
}

export const authTokenStorage = new AuthTokenStorage();

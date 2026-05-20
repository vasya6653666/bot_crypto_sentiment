/**
 * AuthProvider держит сессию (user + tokens) и связывает её с api_http_client.
 * При 401 пытается тихо обновить токен, иначе выкидывает на форму логина.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { authApi } from "./auth_api";
import { authTokenStorage } from "./auth_token_storage";
import { apiHttpClient } from "@/app/shared/api/api_http_client";
import type { AuthSession, AuthUser, LoginRequest } from "./auth_types";

interface AuthContextValue {
  user: AuthUser | null;
  status: "loading" | "anonymous" | "authenticated";
  login: (payload: LoginRequest) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function buildSession(
  resp: { accessToken: string; refreshToken: string; expiresIn: number; user?: AuthUser },
  fallbackUser: AuthUser | null,
): AuthSession {
  const user = resp.user ?? fallbackUser;
  if (!user) throw new Error("Сессия без пользователя");
  return {
    accessToken: resp.accessToken,
    refreshToken: resp.refreshToken,
    expiresAt: Date.now() + resp.expiresIn * 1000,
    user,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [status, setStatus] = useState<AuthContextValue["status"]>("loading");
  // защита от параллельных refresh-запросов
  const refreshInFlight = useRef<Promise<string | null> | null>(null);

  const performRefresh = useCallback(async (): Promise<string | null> => {
    const stored = authTokenStorage.load();
    if (!stored) return null;

    if (refreshInFlight.current) return refreshInFlight.current;

    refreshInFlight.current = (async () => {
      try {
        const resp = await authApi.refresh(stored.refreshToken);
        const newSession = buildSession(resp, stored.user);
        authTokenStorage.save(newSession);
        setUser(newSession.user);
        return newSession.accessToken;
      } catch {
        authTokenStorage.clear();
        setUser(null);
        setStatus("anonymous");
        return null;
      } finally {
        refreshInFlight.current = null;
      }
    })();
    return refreshInFlight.current;
  }, []);

  // Конфигурируем HTTP-клиент один раз. Он будет дёргать наш refresh при 401.
  useEffect(() => {
    apiHttpClient.configure({
      getAccessToken: () => authTokenStorage.getAccessToken(),
      onUnauthorized: () => performRefresh(),
    });
  }, [performRefresh]);

  // Восстанавливаем сессию при загрузке.
  useEffect(() => {
    const stored = authTokenStorage.load();
    if (!stored) {
      setStatus("anonymous");
      return;
    }
    setUser(stored.user);
    setStatus("authenticated");

    // если access протух — обновим в фоне
    if (stored.expiresAt < Date.now() + 30_000) {
      void performRefresh();
    }
  }, [performRefresh]);

  const login = useCallback(async (payload: LoginRequest) => {
    const resp = await authApi.login(payload);
    const session = buildSession(resp, resp.user);
    authTokenStorage.save(session);
    setUser(session.user);
    setStatus("authenticated");
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // даже если бэк не ответил — считаем что вышли
    }
    authTokenStorage.clear();
    setUser(null);
    setStatus("anonymous");
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, status, login, logout }),
    [user, status, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth должен быть внутри AuthProvider");
  return ctx;
}

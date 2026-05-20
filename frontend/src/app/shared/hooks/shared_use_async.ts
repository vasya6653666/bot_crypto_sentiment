/**
 * Минималистичный хук для асинхронной загрузки данных без TanStack Query.
 * Контролирует состояния loading/data/error и поддерживает refresh + auto-poll.
 */
import { useCallback, useEffect, useRef, useState } from "react";

interface UseAsyncOptions {
  /** Если задано — запрашивать заново каждые N миллисекунд. */
  pollIntervalMs?: number;
  /** Если false — не запускать автоматически. По умолчанию true. */
  enabled?: boolean;
}

export interface UseAsyncResult<T> {
  data: T | null;
  loading: boolean;
  error: Error | null;
  refresh: () => Promise<void>;
  setData: (next: T | null) => void;
}

export function useAsync<T>(
  fetcher: () => Promise<T>,
  deps: ReadonlyArray<unknown>,
  options: UseAsyncOptions = {},
): UseAsyncResult<T> {
  const { pollIntervalMs, enabled = true } = options;
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState<Error | null>(null);
  // храним актуальную ссылку на fetcher без пересоздания useCallback
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetcherRef.current();
      setData(result);
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!enabled) return;
    void load();
    if (!pollIntervalMs) return;
    const id = window.setInterval(() => {
      void load();
    }, pollIntervalMs);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, pollIntervalMs, ...deps]);

  return { data, loading, error, refresh: load, setData };
}

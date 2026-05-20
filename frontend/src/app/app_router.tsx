/**
 * Простой хеш-роутер без сторонних зависимостей.
 *
 * Хеш-роутер выбран намеренно: он совместим с любым reverse-proxy без
 * настройки fallback'а на index.html. Меняем `location.hash` —
 * меняется текущий route. Поддержка кнопок «назад/вперёд» в браузере
 * работает из коробки за счёт события `hashchange`.
 *
 * Идентификаторы маршрутов совпадают с ключами разделов сайдбара
 * (см. sidebar.tsx).
 */
import { useEffect, useState } from "react";

export type RouteId =
  | "dashboard"
  | "trades"
  | "signals"
  | "sources"
  | "settings"
  | "subscribers"
  | "logs"
  | "control";

const VALID: RouteId[] = [
  "dashboard",
  "trades",
  "signals",
  "sources",
  "settings",
  "subscribers",
  "logs",
  "control",
];

function readHash(): RouteId {
  const raw = window.location.hash.replace(/^#/, "").split("?")[0] || "dashboard";
  return (VALID as string[]).includes(raw) ? (raw as RouteId) : "dashboard";
}

/** Хук, отдающий текущий маршрут и сеттер, который меняет URL. */
export function useHashRoute(): [RouteId, (next: RouteId) => void] {
  const [route, setRoute] = useState<RouteId>(readHash);

  useEffect(() => {
    const onChange = () => setRoute(readHash());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = (next: RouteId) => {
    if (window.location.hash !== `#${next}`) {
      window.location.hash = `#${next}`;
    } else {
      // если кликнули на тот же раздел — всё равно триггерим setRoute,
      // чтобы вьюшка могла «обновиться» от навигации.
      setRoute(next);
    }
  };

  return [route, navigate];
}

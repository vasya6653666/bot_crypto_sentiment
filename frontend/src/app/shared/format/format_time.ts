/**
 * Форматирование времени и относительных промежутков.
 */

/** Сколько прошло с момента even / now. */
export function formatTimeAgo(date: Date | string | number): string {
  const target = new Date(date);
  const diff = Date.now() - target.getTime();
  const seconds = Math.floor(diff / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);

  if (seconds < 30) return "только что";
  if (minutes < 1) return `${seconds}с назад`;
  if (hours < 1) return `${minutes}м назад`;
  if (days < 1) return `${hours}ч ${minutes % 60}м назад`;
  return `${days}д ${hours % 24}ч назад`;
}

/** Длительность интервала между двумя моментами (или с now), без слова «назад». */
export function formatDuration(start: Date | string | number, end?: Date | string | number): string {
  const startMs = new Date(start).getTime();
  const endMs = end ? new Date(end).getTime() : Date.now();
  const diff = Math.max(0, endMs - startMs);
  const minutes = Math.floor(diff / 60000);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);
  if (days > 0) return `${days}д ${hours % 24}ч`;
  if (hours > 0) return `${hours}ч ${minutes % 60}м`;
  return `${minutes}м`;
}

/** Локальная дата+время в RU. */
export function formatDateTime(date: Date | string | number): string {
  return new Date(date).toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Только время HH:MM:SS. */
export function formatTimeOnly(date: Date | string | number): string {
  return new Date(date).toLocaleTimeString("ru-RU", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

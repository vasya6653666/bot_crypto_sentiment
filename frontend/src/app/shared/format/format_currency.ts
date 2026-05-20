/**
 * Форматирование USD-значений: с разделителем тысяч и подходящим количеством знаков.
 * Для крайне маленьких цен (< 0.001) выводим 8 знаков, иначе — 2.
 */
export function formatUsd(value: number, opts: { sign?: boolean } = {}): string {
  const sign = opts.sign && value > 0 ? "+" : "";
  const absValue = Math.abs(value);
  const fractionDigits = absValue < 0.001 ? 8 : absValue < 1 ? 4 : 2;
  const formatted = absValue.toLocaleString("ru-RU", {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  });
  return `${value < 0 ? "-" : sign}$${formatted}`;
}

/** Цена токена с переменной точностью (для очень малых цен). */
export function formatTokenPrice(price: number): string {
  if (price === 0) return "$0";
  if (price < 0.000001) return `$${price.toExponential(3)}`;
  if (price < 0.01) return `$${price.toFixed(8)}`;
  if (price < 1) return `$${price.toFixed(4)}`;
  return `$${price.toFixed(2)}`;
}

/** Сокращённый вид адреса: первые 4 + последние 4 символа. */
export function shortenAddress(address: string, head = 4, tail = 4): string {
  if (!address) return "";
  if (address.length <= head + tail + 3) return address;
  return `${address.slice(0, head)}…${address.slice(-tail)}`;
}

/** Ссылка на DexScreener для конкретного токена/пары. */
export function dexscreenerLink(addressOrPair: string): string {
  return `https://dexscreener.com/solana/${addressOrPair}`;
}

/** Ссылка на Solscan. */
export function solscanLink(address: string): string {
  return `https://solscan.io/token/${address}`;
}

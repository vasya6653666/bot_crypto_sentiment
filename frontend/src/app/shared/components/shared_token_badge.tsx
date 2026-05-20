import { ExternalLink } from "lucide-react";
import { dexscreenerLink, shortenAddress } from "../format/format_address";
import { cn } from "@/app/components/ui/utils";

interface SharedTokenBadgeProps {
  symbol: string;
  address: string;
  className?: string;
  hideLink?: boolean;
}

/**
 * Единый бейдж токена: символ + укороченный адрес + ссылка на DexScreener.
 * Используется в таблицах, карточках сигналов, модалках.
 */
export function SharedTokenBadge({ symbol, address, className, hideLink }: SharedTokenBadgeProps) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <span className="font-semibold">${symbol}</span>
      <span className="text-xs text-muted-foreground font-mono">{shortenAddress(address)}</span>
      {!hideLink && (
        <a
          href={dexscreenerLink(address)}
          target="_blank"
          rel="noreferrer noopener"
          className="text-muted-foreground hover:text-foreground"
          aria-label={`Открыть ${symbol} в DexScreener`}
        >
          <ExternalLink className="h-3 w-3" />
        </a>
      )}
    </span>
  );
}

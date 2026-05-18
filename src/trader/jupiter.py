from __future__ import annotations

import base64
import logging
from dataclasses import dataclass

import base58
import httpx
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

logger = logging.getLogger("sentiment_bot.trader")

JUPITER_API = "https://quote-api.jup.ag/v6"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOL_MINT = "So11111111111111111111111111111111111111112"
LAMPORTS_PER_SOL = 1_000_000_000
USDC_DECIMALS = 6


@dataclass
class SwapResult:
    success: bool
    tx_signature: str
    input_amount: float
    output_amount: float
    price_impact: float
    error: str = ""


class JupiterTrader:
    def __init__(
        self,
        private_key: str,
        rpc_url: str = "https://api.mainnet-beta.solana.com",
        slippage_bps: int = 500,
        max_position_usd: float = 5.0,
    ) -> None:
        self.rpc_url = rpc_url
        self.slippage_bps = slippage_bps
        self.max_position_usd = max_position_usd
        self._http = httpx.AsyncClient(timeout=30.0)

        key_bytes = base58.b58decode(private_key)
        self.keypair = Keypair.from_bytes(key_bytes)
        self.pubkey = str(self.keypair.pubkey())
        logger.info("Trader initialized for wallet: %s", self.pubkey)

    async def close(self) -> None:
        await self._http.aclose()

    async def get_sol_balance(self) -> float:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getBalance",
            "params": [self.pubkey],
        }
        resp = await self._http.post(self.rpc_url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        lamports = data.get("result", {}).get("value", 0)
        return lamports / LAMPORTS_PER_SOL

    async def get_token_balance(self, mint: str) -> float:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getTokenAccountsByOwner",
            "params": [
                self.pubkey,
                {"mint": mint},
                {"encoding": "jsonParsed"},
            ],
        }
        resp = await self._http.post(self.rpc_url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        accounts = data.get("result", {}).get("value", [])
        if not accounts:
            return 0.0
        info = accounts[0]["account"]["data"]["parsed"]["info"]["tokenAmount"]
        return float(info.get("uiAmount", 0))

    async def get_quote(
        self,
        input_mint: str,
        output_mint: str,
        amount_raw: int,
    ) -> dict | None:
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": str(amount_raw),
            "slippageBps": str(self.slippage_bps),
            "onlyDirectRoutes": "false",
        }
        try:
            resp = await self._http.get(f"{JUPITER_API}/quote", params=params)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            logger.error("Quote failed: %s", exc)
            return None

    async def buy_token(
        self, token_mint: str, amount_usd: float, sol_price_usd: float
    ) -> SwapResult:
        if amount_usd > self.max_position_usd:
            return SwapResult(
                success=False,
                tx_signature="",
                input_amount=amount_usd,
                output_amount=0,
                price_impact=0,
                error=f"Amount ${amount_usd} exceeds max position ${self.max_position_usd}",
            )

        sol_amount = amount_usd / sol_price_usd
        lamports = int(sol_amount * LAMPORTS_PER_SOL)

        logger.info(
            "Buying token %s for ~$%.2f (%.4f SOL)",
            token_mint[:12],
            amount_usd,
            sol_amount,
        )

        quote = await self.get_quote(SOL_MINT, token_mint, lamports)
        if not quote:
            return SwapResult(
                success=False,
                tx_signature="",
                input_amount=amount_usd,
                output_amount=0,
                price_impact=0,
                error="Failed to get quote",
            )

        return await self._execute_swap(quote, amount_usd)

    async def get_token_decimals(self, mint: str) -> int:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getAccountInfo",
            "params": [
                mint,
                {"encoding": "jsonParsed"},
            ],
        }
        try:
            resp = await self._http.post(self.rpc_url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            info = data["result"]["value"]["data"]["parsed"]["info"]
            return int(info["decimals"])
        except Exception as exc:
            logger.warning("Failed to get decimals for %s, defaulting to 9: %s", mint[:12], exc)
            return 9

    async def sell_token(
        self, token_mint: str, amount_tokens: float, decimals: int | None = None
    ) -> SwapResult:
        if decimals is None:
            decimals = await self.get_token_decimals(token_mint)
        raw_amount = int(amount_tokens * (10**decimals))
        logger.info(
            "Selling %.4f of token %s (decimals=%d)", amount_tokens, token_mint[:12], decimals
        )

        quote = await self.get_quote(token_mint, SOL_MINT, raw_amount)
        if not quote:
            return SwapResult(
                success=False,
                tx_signature="",
                input_amount=amount_tokens,
                output_amount=0,
                price_impact=0,
                error="Failed to get sell quote",
            )

        return await self._execute_swap(quote, amount_tokens)

    async def _execute_swap(self, quote: dict, input_amount: float) -> SwapResult:
        swap_body = {
            "quoteResponse": quote,
            "userPublicKey": self.pubkey,
            "wrapAndUnwrapSol": True,
            "dynamicComputeUnitLimit": True,
            "prioritizationFeeLamports": "auto",
        }

        try:
            resp = await self._http.post(f"{JUPITER_API}/swap", json=swap_body)
            resp.raise_for_status()
            swap_data = resp.json()
        except httpx.HTTPError as exc:
            return SwapResult(
                success=False,
                tx_signature="",
                input_amount=input_amount,
                output_amount=0,
                price_impact=0,
                error=f"Swap request failed: {exc}",
            )

        swap_tx_b64 = swap_data.get("swapTransaction", "")
        if not swap_tx_b64:
            return SwapResult(
                success=False,
                tx_signature="",
                input_amount=input_amount,
                output_amount=0,
                price_impact=0,
                error="No swap transaction returned",
            )

        try:
            tx_bytes = base64.b64decode(swap_tx_b64)
            tx = VersionedTransaction.from_bytes(tx_bytes)
            signed_tx = VersionedTransaction(tx.message, [self.keypair])
            signed_bytes = bytes(signed_tx)

            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "sendTransaction",
                "params": [
                    base64.b64encode(signed_bytes).decode("utf-8"),
                    {"encoding": "base64", "skipPreflight": False},
                ],
            }
            resp = await self._http.post(self.rpc_url, json=payload)
            resp.raise_for_status()
            result = resp.json()

            if "error" in result:
                return SwapResult(
                    success=False,
                    tx_signature="",
                    input_amount=input_amount,
                    output_amount=0,
                    price_impact=0,
                    error=f"TX error: {result['error']}",
                )

            tx_sig = result.get("result", "")
            price_impact = float(quote.get("priceImpactPct", 0))
            out_amount = float(quote.get("outAmount", 0))

            logger.info("Swap executed: %s (impact: %.2f%%)", tx_sig, price_impact * 100)

            return SwapResult(
                success=True,
                tx_signature=tx_sig,
                input_amount=input_amount,
                output_amount=out_amount,
                price_impact=price_impact,
            )
        except Exception as exc:
            return SwapResult(
                success=False,
                tx_signature="",
                input_amount=input_amount,
                output_amount=0,
                price_impact=0,
                error=f"Transaction signing/sending failed: {exc}",
            )

    async def get_sol_price_usd(self) -> float:
        try:
            resp = await self._http.get(
                "https://api.dexscreener.com/latest/dex/tokens/"
                "So11111111111111111111111111111111111111112"
            )
            resp.raise_for_status()
            data = resp.json()
            pairs = data.get("pairs", [])
            if pairs:
                return float(pairs[0].get("priceUsd", 0))
        except Exception as exc:
            logger.warning("Failed to get SOL price: %s", exc)
        return 0.0

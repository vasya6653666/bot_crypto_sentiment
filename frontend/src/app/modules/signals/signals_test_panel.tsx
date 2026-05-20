/**
 * Тестовый прогон адреса через текущий промпт без покупки.
 * Полезно для проверки изменений промпта на странице настроек или в дев-режиме.
 */
import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Button } from "@/app/components/ui/button";
import { signalsApi } from "./signals_api";
import { SharedActionBadge } from "@/app/shared/components/shared_action_badge";
import { SharedRiskBadge } from "@/app/shared/components/shared_risk_badge";
import { formatRatioAsPercent } from "@/app/shared/format/format_percent";
import type { SignalDetail } from "./signals_types";
import { toast } from "sonner";

export function SignalsTestPanel() {
  const [address, setAddress] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<SignalDetail | null>(null);

  async function run() {
    if (!address.trim()) return;
    setRunning(true);
    try {
      const r = await signalsApi.test({ tokenAddress: address.trim() });
      setResult(r);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Не удалось запустить тест");
    } finally {
      setRunning(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Тестовый анализ токена</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex gap-2">
          <Input
            placeholder="Адрес токена Solana"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
          />
          <Button onClick={run} disabled={running || !address.trim()}>
            {running ? "Анализ…" : "Проанализировать"}
          </Button>
        </div>

        {result && (
          <div className="space-y-3 p-4 rounded border border-border/60 bg-card/40">
            <div className="flex items-center gap-3">
              <SharedActionBadge action={result.action} />
              <SharedRiskBadge risk={result.riskLevel} />
              <span className="font-mono text-sm">score {result.score.toFixed(2)}</span>
              <span className="text-sm text-muted-foreground">/</span>
              <span className="font-mono text-sm">conf {formatRatioAsPercent(result.confidence)}</span>
              <span className="text-sm text-muted-foreground">/</span>
              <span className="font-mono text-sm">scam {formatRatioAsPercent(result.scamProbability)}</span>
            </div>
            <p className="text-sm italic text-muted-foreground">«{result.reasoning}»</p>
            <details className="text-xs">
              <summary className="cursor-pointer text-muted-foreground">Сырой JSON ответа Claude</summary>
              <pre className="mt-2 p-3 bg-background/60 rounded overflow-x-auto">
                {JSON.stringify(result.rawResponse, null, 2)}
              </pre>
            </details>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

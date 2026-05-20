/**
 * Экран логина. Username + Password (+ опциональный TOTP).
 * Простой, функциональный, без декоративных элементов — как ТЗ требует.
 */
import { useState, type FormEvent } from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/app/components/ui/card";
import { Input } from "@/app/components/ui/input";
import { Label } from "@/app/components/ui/label";
import { Button } from "@/app/components/ui/button";
import { Alert, AlertDescription } from "@/app/components/ui/alert";
import { useAuth } from "./auth_provider";
import { ApiError } from "@/app/shared/api/api_errors";

export function AuthLoginView() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [needTotp, setNeedTotp] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login({
        username: username.trim(),
        password,
        totpCode: needTotp ? totpCode.trim() : undefined,
      });
    } catch (e) {
      if (e instanceof ApiError && e.code === "auth.totp_required") {
        setNeedTotp(true);
        setError("Введите код двухфакторной аутентификации.");
      } else if (e instanceof ApiError && e.code === "auth.invalid_credentials") {
        setError("Неверный логин или пароль.");
      } else if (e instanceof ApiError && e.code === "auth.disabled") {
        setError("Учётная запись отключена.");
      } else if (e instanceof ApiError && e.code === "auth.rate_limited") {
        setError("Слишком много попыток. Попробуйте через несколько минут.");
      } else {
        setError("Не удалось войти. Проверьте соединение.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen w-full flex items-center justify-center bg-background p-6">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-xl">Crypto Sniper</CardTitle>
          <CardDescription>Войдите в панель управления ботом</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="username">Логин</Label>
              <Input
                id="username"
                autoComplete="username"
                autoFocus
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="password">Пароль</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {needTotp && (
              <div className="space-y-2">
                <Label htmlFor="totp">Код 2FA</Label>
                <Input
                  id="totp"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="\d{6}"
                  maxLength={6}
                  required
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                />
              </div>
            )}

            {error && (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Входим…" : "Войти"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}

/**
 * Гард: пока сессия загружается — лоадер; нет сессии — форма логина; есть — children.
 */
import type { ReactNode } from "react";
import { useAuth } from "./auth_provider";
import { AuthLoginView } from "./auth_login_view";

export function AuthRouteGuard({ children }: { children: ReactNode }) {
  const { status } = useAuth();

  if (status === "loading") {
    return (
      <div className="min-h-screen w-full flex items-center justify-center bg-background">
        <div className="text-sm text-muted-foreground">Загрузка…</div>
      </div>
    );
  }

  if (status === "anonymous") return <AuthLoginView />;
  return <>{children}</>;
}

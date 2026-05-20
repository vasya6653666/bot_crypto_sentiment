import { AlertCircle, RotateCcw } from "lucide-react";
import { Button } from "@/app/components/ui/button";

/** Стандартное состояние ошибки с кнопкой «Повторить». */
export function SharedErrorState({
  title = "Не удалось загрузить",
  message,
  onRetry,
}: {
  title?: string;
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <AlertCircle className="h-8 w-8 text-red-500 mb-3" aria-hidden />
      <p className="font-medium">{title}</p>
      {message && <p className="text-sm text-muted-foreground mt-1 max-w-md">{message}</p>}
      {onRetry && (
        <Button size="sm" variant="outline" className="mt-4" onClick={onRetry}>
          <RotateCcw className="h-4 w-4 mr-2" />
          Повторить
        </Button>
      )}
    </div>
  );
}

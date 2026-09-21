/**
 * Error Component
 * Reusable error state with consistent styling
 */

import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ErrorProps {
  message: string;
  onRetry?: () => void;
  showRetry?: boolean;
}

export function Error({ message, onRetry, showRetry = false }: ErrorProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-12">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-accent-red/10">
        <AlertTriangle className="h-8 w-8 text-accent-red" />
      </div>
      <div className="max-w-md text-center">
        <p className="text-sm text-sentinel-300">{message}</p>
      </div>
      {showRetry && onRetry && (
        <button
          onClick={onRetry}
          className="btn-primary flex items-center gap-2"
        >
          <RefreshCw className="h-4 w-4" />
          Retry
        </button>
      )}
    </div>
  );
}

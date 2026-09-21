/**
 * Empty State Component
 * Reusable empty state with consistent styling
 */

import { Inbox } from 'lucide-react';

interface EmptyProps {
  message: string;
  description?: string;
}

export function Empty({ message, description }: EmptyProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-12">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-sentinel-800/50">
        <Inbox className="h-8 w-8 text-sentinel-500" />
      </div>
      <div className="text-center">
        <p className="text-sm font-medium text-sentinel-300">{message}</p>
        {description && (
          <p className="mt-1 text-xs text-sentinel-500">{description}</p>
        )}
      </div>
    </div>
  );
}

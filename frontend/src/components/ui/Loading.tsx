/**
 * Loading Component
 * Reusable loading state with consistent styling
 */

import { Activity } from 'lucide-react';

interface LoadingProps {
  message?: string;
  size?: 'sm' | 'md' | 'lg';
}

export function Loading({ message = 'Loading...', size = 'md' }: LoadingProps) {
  const sizeClasses = {
    sm: 'h-4 w-4',
    md: 'h-6 w-6',
    lg: 'h-8 w-8',
  };

  return (
    <div className="flex flex-col items-center justify-center gap-3 py-12">
      <Activity className={`animate-spin text-accent ${sizeClasses[size]}`} />
      {message && <p className="text-sm text-sentinel-400">{message}</p>}
    </div>
  );
}

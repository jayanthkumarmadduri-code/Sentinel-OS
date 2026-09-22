import React from 'react';

export interface VisionHUDProps {
  status: 'idle' | 'analyzing' | 'success' | 'error';
  observation?: string;
  provider?: string;
  model?: string;
  error?: string;
}

export function VisionHUD({ status, observation, provider, model, error }: VisionHUDProps) {
  if (status === 'idle') return null;

  return (
    <div className="hud-panel border-l-2 border-accent-blue bg-sentinel-900/60 p-3 rounded-r-lg backdrop-blur-sm transition-all duration-300">
      <div className="flex items-center gap-2 mb-2">
        <div className={`h-2 w-2 rounded-full ${status === 'analyzing' ? 'bg-accent animate-pulse' : status === 'success' ? 'bg-accent-green' : 'bg-accent-red'}`} />
        <span className="text-[10px] font-bold uppercase tracking-widest text-sentinel-400">Vision Telemetry</span>
      </div>

      {status === 'analyzing' && (
        <div className="flex items-center gap-2 text-xs text-sentinel-300 animate-pulse">
          <span className="h-1 w-1 bg-accent rounded-full" />
          <span>Analyzing visual input...</span>
        </div>
      )}

      {status === 'success' && (
        <div className="space-y-2">
          <p className="text-xs text-sentinel-100 italic leading-relaxed">
            "{observation}"
          </p>
          {provider && (
            <div className="flex justify-between items-center text-[9px] text-sentinel-500">
              <span>{provider}</span>
              {model && <span>{model}</span>}
            </div>
          )}
        </div>
      )}

      {status === 'error' && (
        <div className="text-xs text-accent-red">
          {error || 'Vision analysis failed'}
        </div>
      )}
    </div>
  );
}

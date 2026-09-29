
export interface ComputerHUDProps {
  enabled: boolean;
  status: 'idle' | 'executing' | 'waiting_confirmation' | 'error';
  currentAction?: {
    type: string;
    parameters: Record<string, any>;
  };
  lastResult?: {
    success: boolean;
    error?: string;
  };
  /** Phase 12E: distinct permission-denied message (Phase 12C/12D backend denials). */
  permissionDenied?: string;
  onConfirm: () => void;
  /** Phase 12E: deny the pending confirmation (optional; hides button when absent). */
  onDeny?: () => void;
}

export function ComputerHUD({ enabled, status, currentAction, lastResult, permissionDenied, onConfirm, onDeny }: ComputerHUDProps) {
  if (!enabled) return null;

  return (
    <div className="hud-panel border-l-2 border-accent-green bg-sentinel-900/60 p-3 rounded-r-lg backdrop-blur-sm transition-all duration-300">
      <div className="flex items-center gap-2 mb-2">
        <div className={`h-2 w-2 rounded-full ${status === 'executing' ? 'bg-accent animate-pulse' : status === 'waiting_confirmation' ? 'bg-yellow-500' : 'bg-sentinel-500'}`} />
        <span className="text-[10px] font-bold uppercase tracking-widest text-sentinel-400">Computer Interface</span>
      </div>

      {status === 'idle' && (
        <div className="text-xs text-sentinel-500">System ready for instructions</div>
      )}

      {status === 'executing' && (
        <div className="flex items-center gap-2 text-xs text-sentinel-300">
          <span className="h-1 w-1 bg-accent rounded-full" />
          <span>Executing action: {currentAction?.type}</span>
        </div>
      )}

      {status === 'waiting_confirmation' && (
        <div className="space-y-3">
          <div className="text-xs text-sentinel-100 bg-accent/10 p-2 rounded border border-accent/20">
            <p className="font-medium mb-1">Confirmation Required</p>
            <p className="text-sentinel-400">Execute {currentAction?.type}?</p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={onConfirm}
              className="flex-1 py-1 text-[10px] font-bold uppercase tracking-tighter bg-accent text-sentinel-900 rounded hover:bg-white transition-colors"
            >
              Confirm
            </button>
            {onDeny && (
              <button
                onClick={onDeny}
                className="flex-1 py-1 text-[10px] font-bold uppercase tracking-tighter border border-accent-red/60 text-accent-red rounded hover:bg-accent-red/10 transition-colors"
              >
                Deny
              </button>
            )}
          </div>
        </div>
      )}

      {permissionDenied && (
        <div className="text-xs text-accent-red bg-accent-red/10 p-2 rounded border border-accent-red/30">
          <p className="font-medium mb-1">Permission Denied</p>
          <p className="text-sentinel-400">{permissionDenied}</p>
        </div>
      )}

      {status === 'error' && (
        <div className="text-xs text-accent-red">
          {lastResult?.error || 'Action failed'}
        </div>
      )}
    </div>
  );
}

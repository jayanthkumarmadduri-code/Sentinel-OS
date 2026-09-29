
export interface WorkflowHUDProps {
  workflowId: string | null;
  status: string;
  currentStepIndex: number;
  totalSteps: number;
  currentStepDescription?: string;
  requiresConfirmation: boolean;
  /**
   * Phase 12E: the current step's server-bound confirmation id (Phase 12B
   * backend contract). Confirmation is impossible without it.
   */
  confirmationId?: string | null;
  onConfirm: (stepId: string, confirmationId: string) => void;
  currentStepId?: string;
  error?: string;
}

export function WorkflowHUD({
  workflowId,
  status,
  currentStepIndex,
  totalSteps,
  currentStepDescription,
  confirmationId,
  onConfirm,
  currentStepId,
  error
}: WorkflowHUDProps) {
  if (!workflowId) return null;

  const progress = totalSteps > 0 ? ((currentStepIndex + 1) / totalSteps) * 100 : 0;

  return (
    <div className="hud-panel border-l-2 border-accent-yellow bg-sentinel-900/60 p-3 rounded-r-lg backdrop-blur-sm transition-all duration-300">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <div className={`h-2 w-2 rounded-full ${status === 'executing' || status === 'observing' ? 'bg-accent animate-pulse' : status === 'waiting_confirmation' ? 'bg-yellow-500' : 'bg-sentinel-500'}`} />
          <span className="text-[10px] font-bold uppercase tracking-widest text-sentinel-400">Workflow Engine</span>
        </div>
        <span className="text-[9px] text-sentinel-500 font-mono">ID: {workflowId.slice(0, 8)}</span>
      </div>

      <div className="space-y-3">
        <div className="space-y-1">
          <div className="flex justify-between text-[9px] text-sentinel-500 uppercase">
            <span>Progress</span>
            <span>{Math.round(progress)}%</span>
          </div>
          <div className="h-1 w-full bg-sentinel-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-accent transition-all duration-500"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>

        <div className="text-xs">
          <p className="text-sentinel-400 text-[10px] uppercase mb-1">Current Step {currentStepIndex + 1}/{totalSteps}</p>
          <p className="text-sentinel-100 italic leading-tight">
            {currentStepDescription || 'Initializing...'}
          </p>
        </div>

        {status === 'waiting_confirmation' && currentStepId && confirmationId && (
          <button
            onClick={() => onConfirm(currentStepId, confirmationId)}
            className="w-full py-1 text-[10px] font-bold uppercase tracking-tighter bg-accent text-sentinel-900 rounded hover:bg-white transition-colors"
          >
            Approve Step
          </button>
        )}

        {error && (
          <div className="text-[10px] text-accent-red italic">
            {error}
          </div>
        )}
      </div>
    </div>
  );
}

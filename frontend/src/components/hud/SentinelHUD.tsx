import { useState, useEffect } from 'react';
import { VisionHUD } from './VisionHUD';
import { ComputerHUD } from './ComputerHUD';
import { WorkflowHUD } from './WorkflowHUD';
import { computerApi } from '@/api/computer';
import { workflowsApi } from '@/api/workflows';

/**
 * Phase 12E: server-bound computer confirmation (Phase 12B backend contract).
 * A gated action response carries a confirmation_id; execution happens only
 * through confirm/deny of that id — never by re-POSTing the action.
 */
export interface PendingComputerConfirmation {
  confirmationId: string;
  actionType: string;
}

interface SentinelHUDProps {
  activeWorkflowId?: string | null;
  /** Phase 12E: the step's server-bound confirmation_id accompanies step_id. */
  onWorkflowConfirm: (workflowId: string, stepId: string, confirmationId: string) => void;
  onComputerConfirm: (action: {
    action_type: string;
    parameters: Record<string, unknown>;
  }) => Promise<void>;
  onComputerConfirmPending: (confirmationId: string) => Promise<void>;
  onComputerDeny: (confirmationId: string) => Promise<void>;
  pendingComputerConfirmation?: PendingComputerConfirmation | null;
  computerPermissionDenied?: string | null;
  currentVisionObservation?: string;
  currentVisionStatus: 'idle' | 'analyzing' | 'success' | 'error';
  visionMetadata?: { provider: string; model: string };
  visionError?: string;
}

export function SentinelHUD({
  activeWorkflowId,
  onWorkflowConfirm,
  onComputerConfirm,
  onComputerConfirmPending,
  onComputerDeny,
  pendingComputerConfirmation,
  computerPermissionDenied,
  currentVisionObservation,
  currentVisionStatus,
  visionMetadata,
  visionError,
}: SentinelHUDProps) {
  const [computerState, setComputerState] = useState<any>(null);
  const [workflowData, setWorkflowData] = useState<any>(null);
  const [computerStatus, setComputerStatus] = useState<'idle' | 'executing' | 'waiting_confirmation' | 'error'>('idle');
  const [computerAction, setComputerAction] = useState<any>(null);
  const [computerError, setComputerError] = useState<string | null>(null);

  // Poll computer state on mount
  useEffect(() => {
    const fetchState = async () => {
      try {
        const state = await computerApi.getState();
        setComputerState(state);
      } catch (err) {
        console.error('Failed to fetch computer state', err);
      }
    };
    fetchState();
  }, []);

  // Poll active workflow state
  useEffect(() => {
    if (!activeWorkflowId) {
      setWorkflowData(null);
      return;
    }

    const pollWorkflow = async () => {
      try {
        const data = await workflowsApi.get(activeWorkflowId);
        setWorkflowData(data);
      } catch (err) {
        console.error('Workflow polling failed', err);
      }
    };

    pollWorkflow();
    const interval = setInterval(pollWorkflow, 3000);
    return () => clearInterval(interval);
  }, [activeWorkflowId]);

  const handleComputerConfirm = async () => {
    // Phase 12E: never confirm without a server-issued confirmation id.
    if (pendingComputerConfirmation) {
      try {
        setComputerStatus('executing');
        await onComputerConfirmPending(pendingComputerConfirmation.confirmationId);
        // Parent clears the pending id; brief executing state, then idle.
        setTimeout(async () => {
          try {
            const state = await computerApi.getState();
            setComputerState(state);
          } catch {
            // State refresh is best-effort only.
          }
          setComputerStatus('idle');
        }, 1000);
      } catch (err) {
        setComputerStatus('error');
        setComputerError(err instanceof Error ? err.message : 'Action failed');
      }
      return;
    }

    // No pending id yet: request the action. The parent's response handling
    // captures the minted confirmation_id (if the action is gated).
    if (!computerAction) return;
    try {
      await onComputerConfirm(computerAction);
      setComputerStatus('waiting_confirmation');
    } catch (err) {
      setComputerStatus('error');
      setComputerError(err instanceof Error ? err.message : 'Action failed');
      setComputerAction(null);
    }
  };

  const handleComputerDeny = async () => {
    // Deny is only meaningful for a server-issued pending confirmation.
    if (!pendingComputerConfirmation) return;
    try {
      await onComputerDeny(pendingComputerConfirmation.confirmationId);
    } catch (err) {
      setComputerStatus('error');
      setComputerError(err instanceof Error ? err.message : 'Action failed');
      return;
    }
    setComputerStatus('idle');
    setComputerError(null);
    setComputerAction(null);
  };

  const effectiveComputerStatus = pendingComputerConfirmation
    ? 'waiting_confirmation'
    : computerStatus;
  const effectiveCurrentAction = pendingComputerConfirmation
    ? { type: pendingComputerConfirmation.actionType, parameters: {} }
    : computerAction;

  return (
    <div className="fixed right-4 top-24 flex flex-col gap-3 w-64 z-50 pointer-events-none">
      <div className="flex flex-col gap-3 pointer-events-auto relative">
        {/* Scanline Effect */}
        <div className="absolute inset-0 pointer-events-none z-10 overflow-hidden rounded-xl">
          <div className="w-full h-[2px] bg-accent/10 animate-scanline" />
        </div>

        <div className="animate-slide-in" style={{ animationDelay: '0ms' }}>
          <VisionHUD
            status={currentVisionStatus}
            observation={currentVisionObservation}
            provider={visionMetadata?.provider}
            model={visionMetadata?.model}
            error={visionError}
          />
        </div>

        <div className="animate-slide-in" style={{ animationDelay: '100ms' }}>
          <ComputerHUD
            enabled={computerState?.enabled ?? false}
            status={effectiveComputerStatus}
            currentAction={effectiveCurrentAction}
            lastResult={{ success: false, error: computerError ?? undefined }}
            permissionDenied={computerPermissionDenied ?? undefined}
            onConfirm={handleComputerConfirm}
            onDeny={handleComputerDeny}
          />
        </div>

        {workflowData && (
          <div className="animate-slide-in" style={{ animationDelay: '200ms' }}>
            <WorkflowHUD
              workflowId={activeWorkflowId || ''}
              status={workflowData.status}
              currentStepIndex={workflowData.current_step_index}
              totalSteps={workflowData.steps.length}
              currentStepDescription={workflowData.steps[workflowData.current_step_index]?.description}
              requiresConfirmation={workflowData.steps[workflowData.current_step_index]?.requires_confirmation}
              currentStepId={workflowData.steps[workflowData.current_step_index]?.step_id}
              confirmationId={workflowData.steps[workflowData.current_step_index]?.confirmation_id}
              onConfirm={(stepId, confirmationId) => onWorkflowConfirm(activeWorkflowId!, stepId, confirmationId)}
              error={workflowData.failure_reason}
            />
          </div>
        )}
      </div>
    </div>
  );
}

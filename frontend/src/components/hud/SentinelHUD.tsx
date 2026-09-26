import { useState, useEffect } from 'react';
import { VisionHUD } from './VisionHUD';
import { ComputerHUD } from './ComputerHUD';
import { WorkflowHUD } from './WorkflowHUD';
import { computerApi } from '@/api/computer';
import { workflowsApi } from '@/api/workflows';

interface SentinelHUDProps {
  activeWorkflowId?: string | null;
  onWorkflowConfirm: (workflowId: string, stepId: string) => void;
  onComputerConfirm: (action: any) => void;
  currentVisionObservation?: string;
  currentVisionStatus: 'idle' | 'analyzing' | 'success' | 'error';
  visionMetadata?: { provider: string; model: string };
  visionError?: string;
}

export function SentinelHUD({
  activeWorkflowId,
  onWorkflowConfirm,
  onComputerConfirm,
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
    if (!computerAction) return;
    try {
      // Parent-mediated flow: Chat.tsx executes the action with the user-granted
      // confirmation, so SentinelHUD must not duplicate the execution path.
      await onComputerConfirm(computerAction);
      setComputerStatus('executing');
      // Refresh state after action
      setTimeout(async () => {
        const state = await computerApi.getState();
        setComputerState(state);
        // Action executed: clear pending action and return HUD to idle
        setComputerAction(null);
        setComputerStatus('idle');
      }, 1000);
    } catch (err) {
      setComputerStatus('error');
      setComputerError(err instanceof Error ? err.message : 'Action failed');
      // Failed action is no longer pending
      setComputerAction(null);
    }
  };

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
            status={computerStatus}
            currentAction={computerAction}
            lastResult={{ success: false, error: computerError ?? undefined }}
            onConfirm={handleComputerConfirm}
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
              onConfirm={(stepId) => onWorkflowConfirm(activeWorkflowId!, stepId)}
              error={workflowData.failure_reason}
            />
          </div>
        )}
      </div>
    </div>
  );
}

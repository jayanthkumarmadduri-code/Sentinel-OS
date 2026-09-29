/**
 * Workflows API
 * Phase 11A: Basic API structure (full UI implementation in later phase)
 */

import { getApiClient } from './client';
import type {
  WorkflowCreateRequest,
  WorkflowConfirmRequest,
  WorkflowResponse,
} from './types';

export const workflowsApi = {
  /**
   * Create a new workflow from a goal
   */
  async create(request: WorkflowCreateRequest): Promise<WorkflowResponse> {
    const client = getApiClient();
    return client.post<WorkflowResponse>('/workflows', request);
  },

  /**
   * Get a workflow by ID
   */
  async get(workflowId: string): Promise<WorkflowResponse> {
    const client = getApiClient();
    return client.get<WorkflowResponse>(`/workflows/${workflowId}`);
  },

  /**
   * Execute a workflow
   */
  async execute(workflowId: string): Promise<WorkflowResponse> {
    const client = getApiClient();
    return client.post<WorkflowResponse>(`/workflows/${workflowId}/execute`, {});
  },

  /**
   * Cancel a workflow
   */
  async cancel(workflowId: string): Promise<WorkflowResponse> {
    const client = getApiClient();
    return client.post<WorkflowResponse>(`/workflows/${workflowId}/cancel`, {});
  },

  /**
   * Confirm a step requiring confirmation. Phase 12B: the request must carry
   * the complete { step_id, confirmation_id } pair (enforced by the request
   * type); no confirmation id is ever generated client-side.
   */
  async confirmStep(
    workflowId: string,
    request: WorkflowConfirmRequest
  ): Promise<WorkflowResponse> {
    const client = getApiClient();
    return client.post<WorkflowResponse>(
      `/workflows/${workflowId}/confirm`,
      request
    );
  },

  /**
   * Resume a workflow after confirmation
   */
  async resume(workflowId: string): Promise<WorkflowResponse> {
    const client = getApiClient();
    return client.post<WorkflowResponse>(`/workflows/${workflowId}/resume`, {});
  },
};

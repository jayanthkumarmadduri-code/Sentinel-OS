/**
 * Computer Use API
 * Phase 11A: Basic API structure (full UI implementation in later phase)
 */

import { getApiClient } from './client';
import type {
  ComputerStateResponse,
  ComputerActionResponse,
} from './types';

export const computerApi = {
  /**
   * Get computer-use configuration state
   */
  async getState(): Promise<ComputerStateResponse> {
    const client = getApiClient();
    return client.get<ComputerStateResponse>('/computer/state');
  },

  /**
   * Execute a computer action
   */
  async executeAction(
    action: { action_type: string; parameters: Record<string, unknown> },
    confirmationGranted: boolean
  ): Promise<ComputerActionResponse> {
    const client = getApiClient();
    return client.post<ComputerActionResponse>(
      `/computer/action?confirmation_granted=${confirmationGranted}`,
      action,
      undefined,
      false
    );
  },

  /**
   * Confirm a pending computer action (Phase 12B server-bound flow).
   * The request carries ONLY the confirmation id: the exact action executed
   * is the server-held snapshot.
   */
  async confirmAction(confirmationId: string): Promise<ComputerActionResponse> {
    const client = getApiClient();
    return client.post<ComputerActionResponse>(
      `/computer/actions/${confirmationId}/confirm`
    );
  },

  /**
   * Deny a pending computer action. Only the owning user may deny.
   */
  async denyAction(confirmationId: string): Promise<{ success: boolean; denied: boolean; confirmation_id: string }> {
    const client = getApiClient();
    return client.post<{
      success: boolean;
      denied: boolean;
      confirmation_id: string;
    }>(`/computer/actions/${confirmationId}/deny`);
  },

  /**
   * Capture the current screen
   */
  async captureScreen(
    maxWidth?: number,
    maxHeight?: number,
    imageFormat: string = 'png'
  ): Promise<ComputerActionResponse> {
    const client = getApiClient();
    const queryParams: Record<string, string> = {};
    if (maxWidth) queryParams.max_width = maxWidth.toString();
    if (maxHeight) queryParams.max_height = maxHeight.toString();
    queryParams.image_format = imageFormat;
    const queryString = new URLSearchParams(queryParams).toString();
    const endpoint = queryString ? `/computer/screen?${queryString}` : '/computer/screen';
    return client.post<ComputerActionResponse>(endpoint, {});
  },
};

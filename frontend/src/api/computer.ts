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

/**
 * Sentinel API
 */

import { getApiClient } from './client';
import type { SentinelChatRequest, SentinelChatResponse } from './types';

export const sentinelApi = {
  /**
   * Send a message to the Sentinel orchestrator
   */
  async chat(request: SentinelChatRequest): Promise<SentinelChatResponse> {
    const client = getApiClient();
    return client.post<SentinelChatResponse>('/sentinel/chat', request);
  },
};

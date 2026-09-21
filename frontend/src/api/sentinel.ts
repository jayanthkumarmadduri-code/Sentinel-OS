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

  /**
   * Check backend health status
   */
  async checkHealth(): Promise<{ online: boolean }> {
    const client = getApiClient();
    try {
      // Health check is usually at the root or /health, skipping auth
      await client.get<{ status: string }>('/health', {}, true);
      return { online: true };
    } catch {
      return { online: false };
    }
  },
};

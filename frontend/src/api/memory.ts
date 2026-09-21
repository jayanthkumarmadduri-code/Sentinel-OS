/**
 * Memory API
 */

import { getApiClient } from './client';
import type {
  MemoryCreateRequest,
  MemoryUpdateRequest,
  MemoryResponse,
  MemoryListResponse,
} from './types';

export const memoryApi = {
  /**
   * Create a new memory
   */
  async create(request: MemoryCreateRequest): Promise<MemoryResponse> {
    const client = getApiClient();
    return client.post<MemoryResponse>('/memory', request);
  },

  /**
   * List memories with optional filtering
   */
  async list(params?: { limit?: number; memory_type?: string }): Promise<MemoryListResponse> {
    const client = getApiClient();
    if (!params) {
      return client.get<MemoryListResponse>('/memory');
    }
    const queryParams: Record<string, string> = {};
    if (params.limit) queryParams.limit = params.limit.toString();
    if (params.memory_type) queryParams.memory_type = params.memory_type;
    const queryString = new URLSearchParams(queryParams).toString();
    const endpoint = queryString ? `/memory?${queryString}` : '/memory';
    return client.get<MemoryListResponse>(endpoint);
  },

  /**
   * Get a specific memory by ID
   */
  async get(id: number): Promise<MemoryResponse> {
    const client = getApiClient();
    return client.get<MemoryResponse>(`/memory/${id}`);
  },

  /**
   * Update an existing memory
   */
  async update(id: number, request: MemoryUpdateRequest): Promise<MemoryResponse> {
    const client = getApiClient();
    return client.put<MemoryResponse>(`/memory/${id}`, request);
  },

  /**
   * Delete a memory
   */
  async delete(id: number): Promise<void> {
    const client = getApiClient();
    return client.delete<void>(`/memory/${id}`);
  },
};

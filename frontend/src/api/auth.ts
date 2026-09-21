/**
 * Authentication API
 */

import { getApiClient } from './client';
import type {
  LoginRequest,
  TokenResponse,
  CurrentUserResponse,
} from './types';

const BASE_URL = 'http://127.0.0.1:8000/api/v1';

export const authApi = {
  /**
   * Login with username and password
   * Uses direct fetch to avoid circular dependency with client initialization
   */
  async login(credentials: LoginRequest): Promise<TokenResponse> {
    const response = await fetch(`${BASE_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(credentials),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Login failed');
    }

    return response.json() as Promise<TokenResponse>;
  },

  /**
   * Get current user information
   */
  async getCurrentUser(): Promise<CurrentUserResponse> {
    const client = getApiClient();
    return client.get<CurrentUserResponse>('/auth/me');
  },
};

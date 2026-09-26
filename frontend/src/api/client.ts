/**
 * Centralized API Client
 * Handles authentication, error handling, and request configuration
 */

import type {
  ApiError,
} from './types';
import {
  NetworkError,
  TimeoutError,
  AuthenticationError,
  ValidationError,
  ApiServerError,
} from './types';

const DEFAULT_BASE_URL = 'http://127.0.0.1:8000/api/v1';
const DEFAULT_TIMEOUT = 30000; // 30 seconds

class ApiClient {
  private baseUrl: string;
  private timeout: number;
  private getToken: () => string | null;
  private onAuthError: () => void;

  constructor(config: {
    baseUrl?: string;
    timeout?: number;
    getToken: () => string | null;
    onAuthError: () => void;
  }) {
    this.baseUrl = config.baseUrl || DEFAULT_BASE_URL;
    this.timeout = config.timeout || DEFAULT_TIMEOUT;
    this.getToken = config.getToken;
    this.onAuthError = config.onAuthError;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    skipAuth: boolean = false
  ): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;
    const token = this.getToken();

    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };

    if (options.headers) {
      if (options.headers instanceof Headers) {
        options.headers.forEach((value, key) => {
          headers[key] = value;
        });
      } else if (Array.isArray(options.headers)) {
        options.headers.forEach(([key, value]) => {
          headers[key] = value;
        });
      } else {
        Object.assign(headers, options.headers);
      }
    }

    if (token && !skipAuth) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        ...options,
        headers,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        await this.handleError(response);
      }

      // Handle empty responses (e.g., 204 No Content)
      if (response.status === 204) {
        return undefined as T;
      }

      return response.json() as Promise<T>;
    } catch (error) {
      clearTimeout(timeoutId);

      if (error instanceof Error) {
        if (error.name === 'AbortError') {
          throw new TimeoutError('Request timed out');
        }
        if (error instanceof TypeError && error.message.includes('fetch')) {
          throw new NetworkError('Network error - unable to connect to server');
        }
      }

      throw error;
    }
  }

  private async handleError(response: Response): Promise<never> {
    let errorData: ApiError = { detail: 'An error occurred' };

    try {
      errorData = await response.json();
    } catch {
      // If response is not JSON, use default error
    }

    const message = errorData.detail || `HTTP ${response.status}`;

    switch (response.status) {
      case 401:
        this.onAuthError();
        throw new AuthenticationError(message);
      case 403:
        throw new AuthenticationError('Access forbidden');
      case 404:
        throw new ValidationError('Resource not found');
      case 422:
        throw new ValidationError(message);
      case 500:
      case 502:
      case 503:
        throw new ApiServerError('Server error - please try again later');
      default:
        throw new Error(message);
    }
  }

  async get<T>(endpoint: string, options?: RequestInit, skipAuth?: boolean): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'GET' }, skipAuth);
  }

  async post<T>(endpoint: string, data?: unknown, options?: RequestInit, skipAuth?: boolean): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: data ? JSON.stringify(data) : undefined,
    }, skipAuth);
  }

  async put<T>(endpoint: string, data?: unknown, options?: RequestInit, skipAuth?: boolean): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: data ? JSON.stringify(data) : undefined,
    }, skipAuth);
  }

  async delete<T>(endpoint: string, options?: RequestInit, skipAuth?: boolean): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'DELETE' }, skipAuth);
  }

  async upload<T>(
    endpoint: string,
    formData: FormData,
    options?: RequestInit,
    skipAuth?: boolean
  ): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;
    const token = this.getToken();

    const headers: Record<string, string> = {};

    if (options?.headers) {
      if (options.headers instanceof Headers) {
        options.headers.forEach((value, key) => {
          headers[key] = value;
        });
      } else if (Array.isArray(options.headers)) {
        options.headers.forEach(([key, value]) => {
          headers[key] = value;
        });
      } else {
        Object.assign(headers, options.headers);
      }
    }

    if (token && !skipAuth) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    // Don't set Content-Type for FormData - browser sets it with boundary
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        ...options,
        method: 'POST',
        headers,
        body: formData,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        await this.handleError(response);
      }

      // Handle empty responses (e.g., 204 No Content)
      if (response.status === 204) {
        return undefined as T;
      }

      return response.json() as Promise<T>;
    } catch (error) {
      clearTimeout(timeoutId);

      if (error instanceof Error) {
        if (error.name === 'AbortError') {
          throw new TimeoutError('Request timed out');
        }
        if (error instanceof TypeError && error.message.includes('fetch')) {
          throw new NetworkError('Network error - unable to connect to server');
        }
      }

      throw error;
    }
  }
}

let clientInstance: ApiClient | null = null;

export function initializeApiClient(config: {
  baseUrl?: string;
  timeout?: number;
  getToken: () => string | null;
  onAuthError: () => void;
}): ApiClient {
  clientInstance = new ApiClient(config);
  return clientInstance;
}

export function getApiClient(): ApiClient {
  if (!clientInstance) {
    throw new Error('API client not initialized. Call initializeApiClient first.');
  }
  return clientInstance;
}

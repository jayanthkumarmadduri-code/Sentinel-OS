/**
 * Authentication Context
 * Manages authentication state and provides auth methods
 */

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authApi } from '@/api/auth';
import type { CurrentUserResponse } from '@/api/types';
import { initializeApiClient, getApiClient } from '@/api/client';

interface AuthContextType {
  isAuthenticated: boolean;
  isLoading: boolean;
  currentUser: CurrentUserResponse | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  refreshSession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

/**
 * Authentication Provider
 * Wraps the application and provides authentication state
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [currentUser, setCurrentUser] = useState<CurrentUserResponse | null>(null);

  // Token storage using localStorage
  // Note: In Electron, localStorage is sandboxed and secure
  const getToken = useCallback((): string | null => {
    return localStorage.getItem('sentinel_token');
  }, []);

  const setToken = useCallback((token: string | null) => {
    if (token) {
      localStorage.setItem('sentinel_token', token);
    } else {
      localStorage.removeItem('sentinel_token');
    }
  }, []);

  // Initialize API client with token and auth error handler
  useEffect(() => {
    initializeApiClient({
      baseUrl: 'http://127.0.0.1:8000/api/v1',
      timeout: 30000,
      getToken,
      onAuthError: () => {
        // Clear token and redirect to login on auth error
        setToken(null);
        setIsAuthenticated(false);
        setCurrentUser(null);
      },
    });
  }, [getToken, setToken]);

  // Check for existing token and verify session on mount
  useEffect(() => {
    const verifySession = async () => {
      const token = getToken();
      if (!token) {
        setIsLoading(false);
        return;
      }

      try {
        const user = await authApi.getCurrentUser();
        setCurrentUser(user);
        setIsAuthenticated(true);
      } catch (error) {
        // Token is invalid or expired
        setToken(null);
        setIsAuthenticated(false);
        setCurrentUser(null);
      } finally {
        setIsLoading(false);
      }
    };

    verifySession();
  }, [getToken, setToken]);

  const login = useCallback(async (username: string, password: string) => {
    setIsLoading(true);
    try {
      const tokenResponse = await authApi.login({ username, password });
      setToken(tokenResponse.access_token);

      // Fetch current user after successful login
      const user = await authApi.getCurrentUser();
      setCurrentUser(user);
      setIsAuthenticated(true);
    } finally {
      setIsLoading(false);
    }
  }, [setToken]);

  const logout = useCallback(() => {
    setToken(null);
    setIsAuthenticated(false);
    setCurrentUser(null);
  }, [setToken]);

  const refreshSession = useCallback(async () => {
    const token = getToken();
    if (!token) {
      throw new Error('No token found');
    }

    try {
      const user = await authApi.getCurrentUser();
      setCurrentUser(user);
      setIsAuthenticated(true);
    } catch (error) {
      setToken(null);
      setIsAuthenticated(false);
      setCurrentUser(null);
      throw error;
    }
  }, [getToken, setToken]);

  const value: AuthContextType = {
    isAuthenticated,
    isLoading,
    currentUser,
    login,
    logout,
    refreshSession,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/**
 * Hook to use authentication context
 */
export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

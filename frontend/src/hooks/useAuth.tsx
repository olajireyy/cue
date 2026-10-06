import { clearOffline } from '../services/offline';
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import { UserProfile, UserPreferences } from '../types';
import { useToast } from './useToast';
import { unregisterNativeDevice } from '../services/nativeAlarms';

interface AuthContextType {
  user: UserProfile | null;
  preferences: UserPreferences | null;
  isAuthenticated: boolean;
  loading: boolean;
  login: (credentials: { username: string; password: string }) => Promise<void>;
  register: (data: { full_name?: string; username: string; email: string; password: string }) => Promise<void>;
  logout: () => Promise<void>;
  refreshAuth: () => Promise<void>;
  updateOnboarding: (action: 'manual' | 'complete') => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const { showToast } = useToast();

  const checkAuth = useCallback(async () => {
    try {
      const res = await api.getMe();
      if (res.authenticated && res.user) {
        setUser(res.user);
        setPreferences(res.preferences || null);
        setIsAuthenticated(true);
      } else {
        setUser(null);
        setPreferences(null);
        setIsAuthenticated(false);
      }
    } catch {
      setUser(null);
      setPreferences(null);
      setIsAuthenticated(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const login = async (credentials: { username: string; password: string }) => {
    clearOffline();
    setLoading(true);
    try {
      const res = await api.login(credentials);
      if (res.success && res.user) {
        setUser(res.user);
        setIsAuthenticated(true);
        void api.getMe().catch(() => {});
        showToast(res.message || `Welcome back, ${res.user.display_name}!`, 'success');
      } else {
        throw new Error(res.message || 'Login failed');
      }
    } catch (err: any) {
      setIsAuthenticated(false);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const register = async (data: { full_name?: string; username: string; email: string; password: string }) => {
    clearOffline();
    setLoading(true);
    try {
      const res = await api.register(data);
      if (res.success && res.user) {
        setUser(res.user);
        setIsAuthenticated(true);
        void api.getMe().catch(() => {});
        showToast(res.message || 'Account created successfully!', 'success');
      } else {
        throw new Error(res.message || 'Registration failed');
      }
    } catch (err: any) {
      setIsAuthenticated(false);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    clearOffline();
    try { await unregisterNativeDevice(); } catch {}
    try {
      await api.logout();
    } catch {}
    setUser(null);
    setPreferences(null);
    setIsAuthenticated(false);
    showToast('You have been logged out.', 'info');
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        preferences,
        isAuthenticated,
        loading,
        login,
        register,
        logout,
        refreshAuth: checkAuth,
        updateOnboarding: async (action) => {
          const state = await api.updateOnboarding(action);
          setUser((current) => current ? { ...current, ...state } : current);
        },
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

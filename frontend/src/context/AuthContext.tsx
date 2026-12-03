'use client';

// React Context for Authentication & Profile State (Sprint 1)
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { AuthService, ProfileService, type RegisterData, type AuthSession } from '../services/authService';
import { USER_ROLES, type RegistrationRole, type User, type UserRole } from '../constants/initialData';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  role: UserRole | null;
  isAuthenticated: boolean;
  isLister: boolean;
  isTenant: boolean;
  isAdmin: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<{ user: User; token: string }>;
  register: (data: RegisterData) => Promise<{ user: User; token: string }>;
  loginWithGoogle: (
    idToken: string,
    preferredRole?: RegistrationRole,
    mode?: 'signin' | 'signup',
  ) => Promise<AuthSession>;
  logout: () => void;
  deleteAccount: () => Promise<void>;
  updateProfile: (profileData: Partial<Pick<User, 'firstName' | 'lastName' | 'phone' | 'company' | 'preferences'>>) => Promise<User>;
  changePassword: (oldPass: string, newPass: string) => Promise<boolean>;
  isAuthModalOpen: boolean;
  openAuthModal: (tab?: string, role?: RegistrationRole) => void;
  closeAuthModal: () => void;
  authModalTab: string;
  setAuthModalTab: React.Dispatch<React.SetStateAction<string>>;
  authModalRole: RegistrationRole;
  setAuthModalRole: React.Dispatch<React.SetStateAction<RegistrationRole>>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  // Global Auth Modal controls
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authModalTab, setAuthModalTab] = useState<string>('login'); // 'login' | 'register'
  const [authModalRole, setAuthModalRole] = useState<RegistrationRole>(USER_ROLES.TENANT);

  // Initialize session on mount
  useEffect(() => {
    let active = true;
    AuthService.restoreSession()
      .then((session) => {
        if (!active || !session) return;
        setUser(session.user);
        setToken(session.token);
      })
      .catch((error: unknown) => {
        AuthService.clearSession();
        console.error('Failed to restore auth session:', error);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const openAuthModal = useCallback((tab = 'login', role: RegistrationRole = USER_ROLES.TENANT) => {
    setAuthModalTab(tab);
    setAuthModalRole(role);
    setIsAuthModalOpen(true);
  }, []);

  const closeAuthModal = useCallback(() => {
    setIsAuthModalOpen(false);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await AuthService.loginUser(email, password);
    setUser(res.user);
    setToken(res.token);
    closeAuthModal();
    return res;
  }, [closeAuthModal]);

  const register = useCallback(async (data: RegisterData) => {
    const res = await AuthService.registerUser(data);
    setUser(res.user);
    setToken(res.token);
    closeAuthModal();
    return res;
  }, [closeAuthModal]);

  const loginWithGoogle = useCallback(async (
    idToken: string,
    preferredRole?: RegistrationRole,
    mode: 'signin' | 'signup' = 'signin',
  ) => {
    const res = await AuthService.loginWithGoogle(idToken, preferredRole, mode);
    setUser(res.user);
    setToken(res.token);
    closeAuthModal();
    return res;
  }, [closeAuthModal]);

  const logout = useCallback(() => {
    AuthService.clearSession();
    setUser(null);
    setToken(null);
  }, []);

  const updateProfile = useCallback(async (profileData: Partial<Pick<User, 'firstName' | 'lastName' | 'phone' | 'company' | 'preferences'>>) => {
    if (!user || !token) throw new Error('Not authenticated');
    const updated = await ProfileService.updateProfile(token, user, profileData);
    setUser(updated);
    return updated;
  }, [user, token]);

  const changePassword = useCallback(async (oldPass: string, newPass: string) => {
    if (!user || !token) throw new Error('Not authenticated');
    return ProfileService.changePassword(token, oldPass, newPass);
  }, [user, token]);

  const deleteAccount = useCallback(async () => {
    if (!user || !token) throw new Error('Not authenticated');
    await ProfileService.deleteAccount(token);
    AuthService.clearSession();
    setUser(null);
    setToken(null);
  }, [user, token]);

  const value: AuthContextValue = {
    user,
    token,
    role: user?.role || null,
    isAuthenticated: !!user,
    isLister: user?.role === USER_ROLES.PROPERTY_LISTER,
    isTenant: user?.role === USER_ROLES.TENANT,
    isAdmin: user?.role === USER_ROLES.ADMIN,
    loading,
    login,
    register,
    loginWithGoogle,
    logout,
    deleteAccount,
    updateProfile,
    changePassword,
    isAuthModalOpen,
    openAuthModal,
    closeAuthModal,
    authModalTab,
    setAuthModalTab,
    authModalRole,
    setAuthModalRole
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

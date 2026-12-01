'use client';

import React, { useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { useTheme } from 'next-themes';
import { Bug, X, KeyRound, Mail, LogIn, Building2, Sun, Moon, LogOut } from 'lucide-react';
import { ForgotPasswordModal, VerifyEmailOtpModal } from '../auth';
import { useAuth } from '@/src/context/AuthContext';
import { useProperty } from '@/src/context/PropertyContext';

type ForgotStep = 'email' | 'otp' | 'reset' | 'completed';
type VerifyStep = 'email' | 'otp' | 'verified';

const DEV_ROUTES = [
  { label: 'Home', path: '/' },
  { label: 'Login', path: '/login' },
  { label: 'Signup', path: '/signup' },
  { label: 'Dashboard', path: '/dashboard' },
  { label: 'Explore', path: '/dashboard/explore' },
  { label: 'AI Search', path: '/dashboard/ai-search' },
  { label: 'Shortlist', path: '/dashboard/shortlist' },
  { label: 'Compare', path: '/dashboard/compare' },
  { label: 'Properties', path: '/dashboard/properties' },
  { label: 'Settings', path: '/dashboard/profile' },
  { label: 'Privacy', path: '/privacy' },
  { label: 'Terms', path: '/terms' },
];

/**
 * Floating developer shortcuts drawer rendered exclusively when NODE_ENV === 'development'.
 * Allows jumping straight into OTP modals, auth modals, and routes without prerequisite API calls.
 */
export function DevToolbar() {
  const router = useRouter();
  const pathname = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const { user, role, isAuthenticated, openAuthModal, logout } = useAuth();
  const { openAddProperty } = useProperty();

  const [isOpen, setIsOpen] = useState(false);
  const [forgotStep, setForgotStep] = useState<ForgotStep | null>(null);
  const [verifyStep, setVerifyStep] = useState<VerifyStep | null>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        setIsOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  if (process.env.NODE_ENV !== 'development') return null;

  return (
    <>
      {/* Trigger Pill */}
      <div className="fixed bottom-4 right-4 z-[60] flex flex-col items-end gap-2">
        {isOpen && (
          <div className="w-80 max-w-[calc(100vw-2rem)] max-h-[75vh] overflow-y-auto rounded-2xl border border-border bg-card/95 backdrop-blur-xl p-4 shadow-2xl text-foreground space-y-4">
            <div className="flex items-center justify-between border-b border-border pb-2.5">
              <div className="flex items-center gap-2">
                <span className="inline-flex size-6 items-center justify-center rounded-md bg-amber-500/15 text-amber-600 dark:text-amber-400">
                  <Bug size={14} />
                </span>
                <div>
                  <p className="text-xs font-bold leading-none">Dev Playground</p>
                  <p className="text-[10px] text-muted-foreground mt-0.5 font-mono">
                    {isAuthenticated ? `${user?.email} (${role})` : 'Guest'} · ⌘⇧D
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setIsOpen(false)}
                className="p-1 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted cursor-pointer"
                aria-label="Close dev drawer"
              >
                <X size={14} />
              </button>
            </div>

            {/* Forgot Password Modal Step Triggers */}
            <div className="space-y-1.5">
              <p className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                <KeyRound size={11} /> Forgot Password Modal
              </p>
              <div className="grid grid-cols-4 gap-1.5">
                {(['email', 'otp', 'reset', 'completed'] as ForgotStep[]).map((step) => (
                  <button
                    key={step}
                    type="button"
                    onClick={() => {
                      setForgotStep(step);
                      setIsOpen(false);
                    }}
                    className="px-2 py-1.5 rounded-lg border border-border bg-muted/60 hover:bg-primary hover:text-primary-foreground text-[11px] font-semibold capitalize transition-colors cursor-pointer"
                  >
                    {step}
                  </button>
                ))}
              </div>
            </div>

            {/* Verify Email OTP Modal Step Triggers */}
            <div className="space-y-1.5">
              <p className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                <Mail size={11} /> Email OTP Modal
              </p>
              <div className="grid grid-cols-3 gap-1.5">
                {(['email', 'otp', 'verified'] as VerifyStep[]).map((step) => (
                  <button
                    key={step}
                    type="button"
                    onClick={() => {
                      setVerifyStep(step);
                      setIsOpen(false);
                    }}
                    className="px-2 py-1.5 rounded-lg border border-border bg-muted/60 hover:bg-primary hover:text-primary-foreground text-[11px] font-semibold capitalize transition-colors cursor-pointer"
                  >
                    {step}
                  </button>
                ))}
              </div>
            </div>

            {/* Other Global Modals */}
            <div className="space-y-1.5">
              <p className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                Quick Modals &amp; State
              </p>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    openAuthModal('login');
                    setIsOpen(false);
                  }}
                  className="inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-muted/60 hover:bg-muted text-[11px] font-semibold cursor-pointer"
                >
                  <LogIn size={12} /> Auth (Login)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    openAuthModal('register');
                    setIsOpen(false);
                  }}
                  className="inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-muted/60 hover:bg-muted text-[11px] font-semibold cursor-pointer"
                >
                  <LogIn size={12} /> Auth (Signup)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    openAddProperty();
                    setIsOpen(false);
                  }}
                  className="inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-muted/60 hover:bg-muted text-[11px] font-semibold cursor-pointer"
                >
                  <Building2 size={12} /> Add Property
                </button>
                <button
                  type="button"
                  onClick={() => setTheme(resolvedTheme === 'dark' ? 'light' : 'dark')}
                  className="inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-muted/60 hover:bg-muted text-[11px] font-semibold cursor-pointer"
                >
                  {resolvedTheme === 'dark' ? <Sun size={12} /> : <Moon size={12} />}
                  <span>{resolvedTheme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>
                </button>
              </div>
              {isAuthenticated && (
                <button
                  type="button"
                  onClick={() => logout()}
                  className="w-full inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-red-200 dark:border-red-900/50 bg-red-50 dark:bg-red-950/30 text-red-600 dark:text-red-400 text-[11px] font-semibold cursor-pointer"
                >
                  <LogOut size={12} /> Clear Session
                </button>
              )}
            </div>

            {/* Route Jumper */}
            <div className="space-y-1.5">
              <p className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                Jump to Route
              </p>
              <div className="flex flex-wrap gap-1.5">
                {DEV_ROUTES.map((route) => {
                  const active = pathname === route.path;
                  return (
                    <button
                      key={route.path}
                      type="button"
                      onClick={() => {
                        router.push(route.path);
                        setIsOpen(false);
                      }}
                      className={`px-2 py-1 rounded-md text-[11px] font-medium border transition-colors cursor-pointer ${
                        active
                          ? 'bg-primary text-primary-foreground border-primary'
                          : 'bg-muted/50 text-foreground border-border hover:bg-muted'
                      }`}
                    >
                      {route.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={() => setIsOpen((prev) => !prev)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-amber-500/40 bg-card/90 backdrop-blur-md text-[11px] font-mono font-bold text-amber-600 dark:text-amber-400 shadow-lg hover:bg-card transition-all cursor-pointer"
          title="Toggle Dev Playground (⌘⇧D)"
        >
          <Bug size={13} />
          <span>DEV</span>
        </button>
      </div>

      {/* Directly Mounted Dev Modals */}
      <ForgotPasswordModal
        isOpen={forgotStep !== null}
        onClose={() => setForgotStep(null)}
        initialEmail={user?.email || 'dev@rentmatch.ai'}
        initialStep={forgotStep ?? 'email'}
      />

      <VerifyEmailOtpModal
        isOpen={verifyStep !== null}
        onClose={() => setVerifyStep(null)}
        initialEmail={user?.email || 'dev@rentmatch.ai'}
        initialStep={verifyStep ?? 'email'}
      />
    </>
  );
}

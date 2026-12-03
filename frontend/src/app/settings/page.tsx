'use client';

import React, { useState, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/src/context/AuthContext';
import { useProperty } from '@/src/context/PropertyContext';
import {
  KeyRound,
  Trash2,
} from 'lucide-react';
import { BlurFade } from '@/src/components/ui/blur-fade';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent } from '@/src/components/ui/card';
import { ForgotPasswordModal } from '@/src/components/auth';
import { DeleteConfirmModal } from '@/src/components/property';

type SettingsTab = 'my-details' | 'password';

const TABS: { id: SettingsTab; label: string }[] = [
  { id: 'my-details', label: 'My details' },
  { id: 'password', label: 'Password' },
];

function resolveSettingsTab(tabParam: string | null): SettingsTab {
  if (tabParam === 'security' || tabParam === 'password') return 'password';
  return 'my-details';
}

function SettingsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, isLister, isAdmin, updateProfile, changePassword, deleteAccount } = useAuth();
  const { showToast } = useProperty();

  const tabParam = searchParams.get('tab');
  const [activeTab, setActiveTab] = useState<SettingsTab>(() => resolveSettingsTab(tabParam));
  const [searchQuery, setSearchQuery] = useState('');

  // Account details
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [phone, setPhone] = useState('');

  // Password & Forgot Password modal state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isPasswordUpdating, setIsPasswordUpdating] = useState(false);
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);

  const [isSaving, setIsSaving] = useState(false);
  const [isDeleteAccountOpen, setIsDeleteAccountOpen] = useState(false);
  const [isDeletingAccount, setIsDeletingAccount] = useState(false);

  // Sync state with authenticated user
  useEffect(() => {
    if (user) {
      setFirstName(user.firstName || '');
      setLastName(user.lastName && user.lastName !== 'User' ? user.lastName : '');
      setPhone(user.phone || '');
    }
  }, [user]);

  useEffect(() => {
    setActiveTab(resolveSettingsTab(tabParam));
  }, [tabParam]);

  const handleSelectTab = (tabId: SettingsTab) => {
    setActiveTab(tabId);
    router.replace(`/settings?tab=${tabId}`, { scroll: false });
  };

  const handleSaveChanges = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isLister && phone.replace(/\D/g, '').length < 10) {
      showToast('A valid 10-digit WhatsApp / phone number is mandatory for landlord accounts.', 'error');
      return;
    }
    setIsSaving(true);

    try {
      await updateProfile({
        firstName: firstName || user?.firstName || 'User',
        lastName: lastName || user?.lastName,
        phone,
      });

      showToast('Settings saved successfully!', 'success');
    } catch (err: unknown) {
      const msg = (err as Error).message || 'Failed to save settings.';
      showToast(msg, 'error');
    } finally {
      setIsSaving(false);
    }
  };

  const handlePasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword.length < 8) {
      showToast('New password must be at least 8 characters.', 'error');
      return;
    }
    if (newPassword !== confirmPassword) {
      showToast('New passwords do not match.', 'error');
      return;
    }

    setIsPasswordUpdating(true);
    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      showToast('Password updated successfully!', 'success');
    } catch (err: unknown) {
      showToast((err as Error).message || 'Failed to update password.', 'error');
    } finally {
      setIsPasswordUpdating(false);
    }
  };

  const safeLastName = user?.lastName && user.lastName !== 'User' ? user.lastName : '';
  const fullName = user ? [user.firstName, safeLastName].filter(Boolean).join(' ') : 'User';
  const userInitials = `${user?.firstName?.[0] || 'U'}${safeLastName?.[0] || ''}`.toUpperCase();

  const handleDeleteAccount = async () => {
    setIsDeletingAccount(true);
    try {
      await deleteAccount();
      setIsDeleteAccountOpen(false);
      showToast('Your account has been permanently deleted.', 'success');
      router.replace('/');
    } catch (err: unknown) {
      showToast((err as Error).message || 'Failed to delete account.', 'error');
    } finally {
      setIsDeletingAccount(false);
    }
  };

  const visibleTabs = searchQuery.trim()
    ? TABS.filter((tab) => tab.label.toLowerCase().includes(searchQuery.trim().toLowerCase()))
    : TABS;

  return (
    <div className="w-full max-w-6xl mx-auto space-y-6 pb-20 select-none">

      {/* 2. Top Navigation Tabs */}
      <div className="w-full overflow-x-auto no-scrollbar pt-1">
        <div className="inline-flex items-center gap-1 p-1 rounded-lg border border-border bg-card/40 min-w-full sm:min-w-0">
          {visibleTabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => handleSelectTab(tab.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium transition-all cursor-pointer whitespace-nowrap ${
                  isActive
                    ? 'bg-muted dark:bg-zinc-800 text-foreground shadow-2xs'
                    : 'text-muted-foreground hover:text-foreground hover:bg-muted/50'
                }`}
              >
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 3. Tab Content Area */}
      <BlurFade key={activeTab} delay={0.04} inView>
        {/* Tab: My details */}
        {activeTab === 'my-details' && (
          <div className="space-y-6 pt-6">
            <div className="pb-5 border-b border-border">
              <h2 className="text-lg font-semibold text-foreground">My Details</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Manage your legal name, contact phone, and account details.
              </p>
            </div>

            <form onSubmit={handleSaveChanges} className="space-y-6 max-w-2xl">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-foreground">First Name</label>
                  <input
                    type="text"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm bg-card border border-border rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-foreground">Last Name</label>
                  <input
                    type="text"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm bg-card border border-border rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-foreground">Email Address</label>
                <input
                  type="email"
                  disabled
                  value={user?.email || ''}
                  className="w-full px-3.5 py-2 text-sm bg-muted border border-border rounded-lg text-muted-foreground cursor-not-allowed"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-foreground">
                  {isLister ? 'Phone Number (WhatsApp) *' : 'Phone Number'}
                </label>
                <input
                  type="tel"
                  required={isLister}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 98765 43210"
                  className="w-full px-3.5 py-2 text-sm bg-card border border-border rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
                />
              </div>

              <div className="pt-4 flex items-center justify-end gap-3 border-t border-border">
                <Button
                  type="submit"
                  disabled={isSaving}
                  className="cursor-pointer"
                >
                  {isSaving ? 'Saving...' : 'Update Details'}
                </Button>
              </div>
            </form>

            {!isAdmin && (
              <Card size="sm" className="max-w-2xl border-red-200/80 dark:border-red-900/50 bg-red-50/40 dark:bg-red-950/15">
                <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-1">
                  <div className="space-y-1">
                    <p className="text-sm font-semibold text-red-700 dark:text-red-400">Delete Account</p>
                    <p className="text-xs text-muted-foreground">
                      Permanently delete your account, saved preferences, and{isLister ? ' all published property listings.' : ' shortlist history.'}
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="destructive"
                    size="sm"
                    onClick={() => setIsDeleteAccountOpen(true)}
                    className="shrink-0 cursor-pointer"
                  >
                    <Trash2 size={14} />
                    <span>Delete Account</span>
                  </Button>
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {/* Tab: Password */}
        {activeTab === 'password' && (
          <div className="space-y-6 pt-6">
            <div className="pb-5 border-b border-border">
              <h2 className="text-lg font-semibold text-foreground">Password &amp; Security</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Change your account password or reset it via email verification OTP.
              </p>
            </div>

            <form onSubmit={handlePasswordSubmit} className="space-y-4 max-w-xl">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <label className="text-xs font-semibold text-foreground">Current Password</label>
                </div>
                <input
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="Enter current password"
                  className="w-full px-3.5 py-2 text-sm bg-card border border-border rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-foreground">New Password</label>
                <input
                  type="password"
                  required
                  placeholder="Min. 8 characters"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full px-3.5 py-2 text-sm bg-card border border-border rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-foreground">Confirm New Password</label>
                <input
                  type="password"
                  required
                  placeholder="Confirm new password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full px-3.5 py-2 text-sm bg-card border border-border rounded-lg text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
                />
              </div>

              <div className="pt-4 flex items-center justify-end gap-3 border-t border-border">
                <Button
                  type="submit"
                  disabled={isPasswordUpdating}
                  className="cursor-pointer"
                >
                  {isPasswordUpdating ? 'Updating...' : 'Change Password'}
                </Button>
              </div>
            </form>

            {/* Forgot Password / Reset via Email OTP Card */}
            <Card size="sm" className="max-w-xl bg-muted/30">
              <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-1">
                <div className="space-y-1">
                  <p className="text-sm font-semibold text-foreground">Forgot your password?</p>
                  <p className="text-xs text-muted-foreground">
                    Send a 6-digit verification OTP to your registered email address to set a new password without your current one.
                  </p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setIsForgotPasswordOpen(true)}
                  className="shrink-0 cursor-pointer"
                >
                  <KeyRound size={14} />
                  <span>Reset via OTP</span>
                </Button>
              </CardContent>
            </Card>
          </div>
        )}
      </BlurFade>

      <ForgotPasswordModal
        isOpen={isForgotPasswordOpen}
        onClose={() => setIsForgotPasswordOpen(false)}
        initialEmail={user?.email || ''}
      />

      <DeleteConfirmModal
        isOpen={isDeleteAccountOpen}
        title="Delete Your Account?"
        description={
          <>
            Are you sure you want to permanently delete <strong>{user?.email}</strong>?
          </>
        }
        warning={
          isLister
            ? 'This permanently removes your account and all property listings you own from the database. This action cannot be undone.'
            : 'This permanently removes your account, shortlist, and search history from the database. This action cannot be undone.'
        }
        confirmLabel="Delete Account"
        onClose={() => setIsDeleteAccountOpen(false)}
        onConfirm={handleDeleteAccount}
        isDeleting={isDeletingAccount}
      />
    </div>
  );
}

export default function SettingsPage() {
  return (
    <Suspense
      fallback={
        <div className="w-full max-w-5xl mx-auto py-20 text-center">
          <p className="text-xs text-muted-foreground font-mono">Loading settings...</p>
        </div>
      }
    >
      <SettingsContent />
    </Suspense>
  );
}

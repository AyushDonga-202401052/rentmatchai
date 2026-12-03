'use client';

import React, { useState, useEffect, Suspense, useRef } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/src/context/AuthContext';
import { useProperty } from '@/src/context/PropertyContext';
import {
  Search,
  HelpCircle,
  Mail,
  Bold,
  Italic,
  Underline,
  Link2,
  AlignLeft,
  AlignCenter,
  List,
  KeyRound,
} from 'lucide-react';
import { BlurFade } from '@/src/components/ui/blur-fade';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent } from '@/src/components/ui/card';
import { ForgotPasswordModal } from '@/src/components/auth';

type SettingsTab = 'my-details' | 'profile' | 'password';

const TABS: { id: SettingsTab; label: string }[] = [
  { id: 'my-details', label: 'My details' },
  { id: 'profile', label: 'Profile' },
  { id: 'password', label: 'Password' },
];

function resolveSettingsTab(tabParam: string | null): SettingsTab {
  if (tabParam === 'security' || tabParam === 'password') return 'password';
  if (tabParam === 'personal' || tabParam === 'my-details') return 'my-details';
  return 'profile';
}

function SettingsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, isLister, updateProfile, changePassword } = useAuth();
  const { showToast } = useProperty();

  const tabParam = searchParams.get('tab');
  const [activeTab, setActiveTab] = useState<SettingsTab>(() => resolveSettingsTab(tabParam));
  const [searchQuery, setSearchQuery] = useState('');

  // Profile fields
  const [username, setUsername] = useState('');
  const [website, setWebsite] = useState('');
  const [photoUrl, setPhotoUrl] = useState<string>('/images/profile-avatar.png');
  const [bio, setBio] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [showJobTitle, setShowJobTitle] = useState(true);
  const [altEmail, setAltEmail] = useState('');

  // Account details
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [phone, setPhone] = useState('');
  const [company, setCompany] = useState('');

  // Password & Forgot Password modal state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isPasswordUpdating, setIsPasswordUpdating] = useState(false);
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);

  const [isSaving, setIsSaving] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Sync state with authenticated user & saved local profile settings
  useEffect(() => {
    let localProfile: Record<string, unknown> = {};
    if (typeof window !== 'undefined') {
      try {
        localProfile = JSON.parse(localStorage.getItem('user_settings_profile') || '{}') as Record<string, unknown>;
      } catch {
        localProfile = {};
      }
    }

    if (typeof localProfile.website === 'string') setWebsite(localProfile.website);
    if (typeof localProfile.bio === 'string') setBio(localProfile.bio);
    if (typeof localProfile.jobTitle === 'string') setJobTitle(localProfile.jobTitle);
    if (typeof localProfile.showJobTitle === 'boolean') setShowJobTitle(localProfile.showJobTitle);
    if (typeof localProfile.altEmail === 'string') setAltEmail(localProfile.altEmail);
    if (typeof localProfile.photoUrl === 'string' && localProfile.photoUrl) setPhotoUrl(localProfile.photoUrl);

    if (user) {
      setFirstName(user.firstName || '');
      setLastName(user.lastName && user.lastName !== 'User' ? user.lastName : '');
      setPhone(user.phone || '');
      setCompany(user.company || '');
      if (user.avatar && !user.avatar.includes('dicebear')) {
        setPhotoUrl(user.avatar);
      }
      if (typeof localProfile.username === 'string' && localProfile.username) {
        setUsername(localProfile.username);
      } else if (user.email) {
        setUsername(user.email.split('@')[0] || '');
      }
    }
  }, [user]);

  useEffect(() => {
    setActiveTab(resolveSettingsTab(tabParam));
  }, [tabParam]);

  const handleSelectTab = (tabId: SettingsTab) => {
    setActiveTab(tabId);
    router.replace(`/settings?tab=${tabId}`, { scroll: false });
  };

  const handlePhotoUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (file.size > 5 * 1024 * 1024) {
        showToast('Image size must be less than 5MB.', 'error');
        return;
      }
      const reader = new FileReader();
      reader.onload = (event) => {
        if (event.target?.result) {
          setPhotoUrl(event.target.result as string);
          showToast('Profile photo updated.', 'success');
        }
      };
      reader.readAsDataURL(file);
    }
  };

  const handleDeletePhoto = () => {
    setPhotoUrl('/images/profile-avatar.png');
    showToast('Photo reset to default.', 'info');
  };

  const applyFormat = (format: string) => {
    if (format === 'bold') setBio((b) => `**${b}**`);
    else if (format === 'italic') setBio((b) => `*${b}*`);
    else if (format === 'underline') setBio((b) => `_${b}_`);
    else if (format === 'link') setBio((b) => `${b} [link](https://)`);
    else if (format === 'list') setBio((b) => `${b}\n- Item 1\n- Item 2`);
    else if (format === 'align-left') showToast('Aligned left', 'info');
    else if (format === 'align-center') showToast('Aligned center', 'info');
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
        company: company || jobTitle,
      });

      if (typeof window !== 'undefined') {
        localStorage.setItem(
          'user_settings_profile',
          JSON.stringify({ username, website, bio, jobTitle, showJobTitle, altEmail, photoUrl }),
        );
      }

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

  const visibleTabs = searchQuery.trim()
    ? TABS.filter((tab) => tab.label.toLowerCase().includes(searchQuery.trim().toLowerCase()))
    : TABS;

  return (
    <div className="w-full max-w-6xl mx-auto space-y-6 pb-20 select-none">
      {/* 1. Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2">
        <h1 className="text-3xl font-semibold tracking-tight text-foreground">
          Settings
        </h1>

        <div className="relative flex items-center">
          <Search size={16} className="absolute left-3 text-muted-foreground pointer-events-none" />
          <input
            type="text"
            placeholder="Search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full sm:w-64 pl-9 pr-12 py-2 text-sm bg-card/60 dark:bg-zinc-950/60 border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring transition-colors shadow-2xs"
          />
          <kbd className="absolute right-2.5 px-1.5 py-0.5 text-[10px] font-semibold text-muted-foreground bg-muted/60 border border-border/80 rounded select-none pointer-events-none">
            ⌘K
          </kbd>
        </div>
      </div>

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
        {activeTab === 'profile' && (
          <form onSubmit={handleSaveChanges} className="space-y-0">
            <div className="pt-6 pb-5 border-b border-border">
              <h2 className="text-lg font-semibold text-foreground">Profile</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Update your photo and personal details here.
              </p>
            </div>

            {/* Row 1: Username */}
            <div className="py-5 border-b border-border flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="w-full md:w-72 lg:w-80 shrink-0">
                <label className="text-sm font-medium text-foreground">
                  Username <span className="text-zinc-500">*</span>
                </label>
              </div>
              <div className="flex-1 max-w-xl">
                <div className="flex rounded-lg shadow-2xs overflow-hidden">
                  <span className="inline-flex items-center px-3.5 text-sm text-muted-foreground bg-muted/60 border border-r-0 border-border rounded-l-lg select-none">
                    rentmatch.ai/
                  </span>
                  <input
                    type="text"
                    required
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="username"
                    className="flex-1 min-w-0 px-3.5 py-2 text-sm bg-card/60 dark:bg-zinc-950/60 border border-border rounded-r-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring transition-colors"
                  />
                </div>
              </div>
            </div>

            {/* Row 2: Website */}
            <div className="py-5 border-b border-border flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="w-full md:w-72 lg:w-80 shrink-0">
                <label className="text-sm font-medium text-foreground">
                  Website
                </label>
              </div>
              <div className="flex-1 max-w-xl">
                <div className="flex rounded-lg shadow-2xs overflow-hidden">
                  <span className="inline-flex items-center px-3.5 text-sm text-muted-foreground bg-muted/60 border border-r-0 border-border rounded-l-lg select-none">
                    https://
                  </span>
                  <input
                    type="text"
                    value={website}
                    onChange={(e) => setWebsite(e.target.value)}
                    placeholder="your-website.com"
                    className="flex-1 min-w-0 px-3.5 py-2 text-sm bg-card/60 dark:bg-zinc-950/60 border border-border rounded-r-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring transition-colors"
                  />
                </div>
              </div>
            </div>

            {/* Row 3: Your photo */}
            <div className="py-5 border-b border-border flex flex-col md:flex-row md:items-start justify-between gap-4">
              <div className="w-full md:w-72 lg:w-80 shrink-0 space-y-0.5">
                <label className="text-sm font-medium text-foreground">
                  Your photo
                </label>
                <p className="text-xs text-muted-foreground">
                  This will be displayed on your profile.
                </p>
              </div>
              <div className="flex-1 max-w-xl">
                <div className="flex items-center gap-6">
                  <div className="size-16 rounded-full overflow-hidden border border-border shadow-xs shrink-0 bg-muted flex items-center justify-center">
                    {photoUrl ? (
                      <img
                        src={photoUrl}
                        alt={fullName}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <span className="text-base font-bold text-foreground">
                        {userInitials}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-4 text-sm">
                    <button
                      type="button"
                      onClick={handleDeletePhoto}
                      className="font-medium text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
                    >
                      Delete
                    </button>
                    <label className="font-semibold text-foreground hover:text-foreground/80 transition-colors cursor-pointer">
                      Update
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept="image/*"
                        className="sr-only"
                        onChange={handlePhotoUpload}
                      />
                    </label>
                  </div>
                </div>
              </div>
            </div>

            {/* Row 4: Your bio */}
            <div className="py-5 border-b border-border flex flex-col md:flex-row md:items-start justify-between gap-4">
              <div className="w-full md:w-72 lg:w-80 shrink-0 space-y-0.5">
                <div className="flex items-center gap-1.5">
                  <label className="text-sm font-medium text-foreground">
                    Your bio
                  </label>
                  <HelpCircle
                    size={14}
                    className="text-muted-foreground hover:text-foreground transition-colors cursor-help"
                  />
                </div>
                <p className="text-xs text-muted-foreground">
                  Write a short introduction.
                </p>
              </div>
              <div className="flex-1 max-w-xl space-y-2">
                <div className="flex items-center gap-1 text-muted-foreground pb-1">
                  <button
                    type="button"
                    onClick={() => applyFormat('bold')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Bold"
                  >
                    <Bold size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => applyFormat('italic')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Italic"
                  >
                    <Italic size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => applyFormat('underline')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Underline"
                  >
                    <Underline size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => applyFormat('link')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Insert Link"
                  >
                    <Link2 size={15} />
                  </button>
                  <span className="h-4 w-px bg-border mx-1" />
                  <button
                    type="button"
                    onClick={() => applyFormat('align-left')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Align Left"
                  >
                    <AlignLeft size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => applyFormat('align-center')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Align Center"
                  >
                    <AlignCenter size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => applyFormat('list')}
                    className="p-1.5 hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
                    title="Bulleted List"
                  >
                    <List size={15} />
                  </button>
                </div>

                <textarea
                  rows={4}
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  placeholder="Tell landlords or tenants a bit about yourself..."
                  className="w-full bg-card/60 dark:bg-zinc-950/60 border border-border rounded-lg p-3.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring resize-y leading-relaxed shadow-2xs transition-colors"
                />

                <p className="text-xs text-muted-foreground">
                  {Math.max(0, 400 - bio.length)} characters left
                </p>
              </div>
            </div>

            {/* Row 5: Job title */}
            <div className="py-5 border-b border-border flex flex-col md:flex-row md:items-start justify-between gap-4">
              <div className="w-full md:w-72 lg:w-80 shrink-0">
                <label className="text-sm font-medium text-foreground">
                  Job title
                </label>
              </div>
              <div className="flex-1 max-w-xl space-y-3">
                <input
                  type="text"
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                  placeholder="Software Engineer"
                  className="w-full px-3.5 py-2 text-sm bg-card/60 dark:bg-zinc-950/60 border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring shadow-2xs transition-colors"
                />
                <label className="flex items-center gap-2.5 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={showJobTitle}
                    onChange={(e) => setShowJobTitle(e.target.checked)}
                    className="h-4 w-4 rounded border-border text-foreground accent-primary focus:ring-ring"
                  />
                  <span className="text-sm text-muted-foreground">
                    Show my job title in my profile
                  </span>
                </label>
              </div>
            </div>

            {/* Row 6: Alternative contact email */}
            <div className="py-5 border-b border-border flex flex-col md:flex-row md:items-start justify-between gap-4">
              <div className="w-full md:w-72 lg:w-80 shrink-0 space-y-0.5">
                <label className="text-sm font-medium text-foreground">
                  Alternative contact email
                </label>
                <p className="text-xs text-muted-foreground">
                  Enter an alternative email if you&apos;d like to receive notifications elsewhere.
                </p>
              </div>
              <div className="flex-1 max-w-xl">
                <div className="relative">
                  <Mail
                    size={16}
                    className="absolute left-3.5 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none"
                  />
                  <input
                    type="email"
                    value={altEmail}
                    onChange={(e) => setAltEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full pl-10 pr-3.5 py-2 text-sm bg-card/60 dark:bg-zinc-950/60 border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring shadow-2xs transition-colors"
                  />
                </div>
              </div>
            </div>

            {/* Form Action Buttons */}
            <div className="pt-6 flex items-center justify-end gap-3">
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setWebsite('');
                  setBio('');
                  setJobTitle('');
                  setAltEmail('');
                  showToast('Changes discarded', 'info');
                }}
                className="cursor-pointer"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={isSaving}
                className="cursor-pointer"
              >
                {isSaving ? 'Saving...' : 'Save changes'}
              </Button>
            </div>
          </form>
        )}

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

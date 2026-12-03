'use client';

import React, { useState } from 'react';
import { motion } from 'motion/react';
import { Phone, ShieldAlert, X, Loader2 } from 'lucide-react';
import { useAuth } from '@/src/context/AuthContext';
import { useToast } from '@/src/components/ui/notifications';
import { Button } from '@/src/components/ui/button';

interface LandlordPhoneModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSaved?: () => void;
}

export default function LandlordPhoneModal({
  isOpen,
  onClose,
  onSaved,
}: LandlordPhoneModalProps) {
  const { user, updateProfile } = useAuth();
  const { notify } = useToast();
  const [phone, setPhone] = useState(user?.phone || '');
  const [isSaving, setIsSaving] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const digits = phone.replace(/\D/g, '');
    if (digits.length < 10) {
      notify.error(
        'Please enter a valid 10-digit WhatsApp / phone number.',
        'Invalid Phone Number',
      );
      return;
    }

    setIsSaving(true);
    try {
      await updateProfile({
        firstName: user?.firstName || 'Landlord',
        lastName: user?.lastName && user.lastName !== 'User' ? user.lastName : '',
        phone: phone.trim(),
      });
      notify.success(
        'Phone number saved! You can now add and manage property listings.',
        'Phone Saved',
      );
      onSaved?.();
      onClose();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to save phone number.';
      notify.error(msg, 'Update Failed');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-black/60 backdrop-blur-md overflow-y-auto"
      onClick={onClose}
    >
      <motion.div
        role="dialog"
        aria-modal="true"
        aria-label="Add Landlord Phone Number"
        initial={{ opacity: 0, scale: 0.96, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.96, y: 8 }}
        transition={{ type: 'spring', damping: 26, stiffness: 300 }}
        className="relative w-full max-w-md rounded-3xl border border-border bg-card p-5 sm:p-8 shadow-2xl my-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close modal"
          className="absolute top-5 right-5 h-8 w-8 rounded-full border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900 text-zinc-500 hover:text-zinc-950 dark:hover:text-white flex items-center justify-center active:scale-90 transition-transform cursor-pointer"
        >
          <X size={16} />
        </button>

        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/20 mb-3">
          <ShieldAlert size={12} />
          <span>Phone Required for Landlords</span>
        </div>

        <h2 className="text-xl sm:text-2xl font-black text-foreground tracking-tight mb-1.5">
          Add Your WhatsApp Number
        </h2>
        <p className="text-xs sm:text-sm text-muted-foreground mb-5 leading-relaxed">
          Tenants contact property owners directly on WhatsApp. Please add a valid phone number before adding any property.
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="landlord-required-phone"
              className="text-xs font-semibold text-foreground"
            >
              Phone Number (WhatsApp) *
            </label>
            <div className="relative flex items-center">
              <Phone size={15} className="absolute left-3.5 text-muted-foreground pointer-events-none" />
              <input
                id="landlord-required-phone"
                type="tel"
                required
                autoFocus
                placeholder="+91 98765 43210"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-border bg-background text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={onClose}
              disabled={isSaving}
              className="rounded-full cursor-pointer"
            >
              Later
            </Button>
            <Button
              type="submit"
              disabled={isSaving}
              className="rounded-full cursor-pointer"
            >
              {isSaving && <Loader2 size={14} className="animate-spin" />}
              <span>{isSaving ? 'Saving...' : 'Save Phone Number'}</span>
            </Button>
          </div>
        </form>
      </motion.div>
    </div>
  );
}

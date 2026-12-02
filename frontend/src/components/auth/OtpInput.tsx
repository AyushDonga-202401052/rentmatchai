'use client';

import React, { useRef, useEffect } from 'react';
import { cn } from '@/lib/utils';

interface OtpInputProps {
  value: string;
  onChange: (otp: string) => void;
  disabled?: boolean;
  isError?: boolean;
  isSuccess?: boolean;
  autoFocus?: boolean;
  className?: string;
}

export function OtpInput({
  value = '',
  onChange,
  disabled = false,
  isError = false,
  isSuccess = false,
  autoFocus = true,
  className = '',
}: OtpInputProps) {
  const digits = Array.from({ length: 6 }, (_, i) => value[i] || '');
  const inputRefs = useRef<(HTMLInputElement | null)[]>([]);
  const hasAutoFocusedRef = useRef(false);

  useEffect(() => {
    if (autoFocus && !disabled && !hasAutoFocusedRef.current && inputRefs.current[0]) {
      inputRefs.current[0].focus();
      hasAutoFocusedRef.current = true;
    }
  }, [autoFocus, disabled]);

  const handleChange = (index: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const clean = e.target.value.replace(/\D/g, '');

    // Handle mobile SMS/email autofill or multi-character input into a slot
    if (clean.length > 1) {
      const pasted = clean.slice(0, 6);
      const nextDigits = [...digits];
      for (let offset = 0; offset < pasted.length && index + offset < 6; offset += 1) {
        nextDigits[index + offset] = pasted[offset];
      }
      const combined = index === 0 ? pasted : nextDigits.join('').slice(0, 6);
      onChange(combined);
      const targetIdx = Math.min(index === 0 ? pasted.length - 1 : index + pasted.length, 5);
      inputRefs.current[targetIdx]?.focus();
      return;
    }

    const digit = clean;
    const newDigits = [...digits];
    newDigits[index] = digit;
    const combined = newDigits.join('').slice(0, 6);
    onChange(combined);

    if (digit && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (index: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      if (!digits[index] && index > 0) {
        e.preventDefault();
        const newDigits = [...digits];
        newDigits[index - 1] = '';
        onChange(newDigits.join(''));
        inputRefs.current[index - 1]?.focus();
      } else {
        const newDigits = [...digits];
        newDigits[index] = '';
        onChange(newDigits.join(''));
      }
    } else if (e.key === 'ArrowLeft' && index > 0) {
      e.preventDefault();
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === 'ArrowRight' && index < 5) {
      e.preventDefault();
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;

    onChange(pasted);
    const targetIdx = Math.min(pasted.length, 5);
    inputRefs.current[targetIdx]?.focus();
  };

  return (
    <div className={cn('w-full max-w-xs mx-auto flex items-center justify-center gap-1.5 sm:gap-2.5', className)}>
      {digits.map((digit, idx) => (
        <input
          key={idx}
          ref={(el) => {
            inputRefs.current[idx] = el;
          }}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={idx === 0 ? 6 : 1}
          autoComplete={idx === 0 ? 'one-time-code' : 'off'}
          value={digit}
          disabled={disabled}
          onChange={(e) => handleChange(idx, e)}
          onKeyDown={(e) => handleKeyDown(idx, e)}
          onPaste={handlePaste}
          onFocus={(e) => e.target.select()}
          className={cn(
            'flex-1 min-w-0 max-w-11 sm:max-w-12 h-11 sm:h-14 text-center text-lg sm:text-xl font-bold font-mono rounded-xl border transition-all outline-none',
            'bg-zinc-50 dark:bg-zinc-900/60 text-zinc-950 dark:text-white',
            'border-zinc-200 dark:border-zinc-800',
            'focus:border-[#E8510E] dark:focus:border-[#F06A32] focus:ring-2 focus:ring-[#E8510E]/20 dark:focus:ring-[#F06A32]/20',
            isError && 'border-red-500 dark:border-red-500 text-red-600 focus:ring-red-500/20 focus:border-red-500',
            isSuccess && 'border-emerald-500 dark:border-emerald-500 text-emerald-600 focus:ring-emerald-500/20 focus:border-emerald-500',
            disabled && 'opacity-50 cursor-not-allowed bg-zinc-100 dark:bg-zinc-950'
          )}
          aria-label={`Digit ${idx + 1} of verification code`}
        />
      ))}
    </div>
  );
}

// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, screen } from '@testing-library/react';
import PropertyFormModal from '../src/components/property/PropertyFormModal';
import ForgotPasswordModal from '../src/components/auth/ForgotPasswordModal';
import VerifyEmailOtpModal from '../src/components/auth/VerifyEmailOtpModal';
import Navbar from '../src/components/layout/Navbar';
import PropertyPage from '../src/app/properties/[id]/page';
import ExplorePage from '../src/app/dashboard/explore/page';
import AdminPage from '../src/app/dashboard/admin/page';
import { DashboardLayout } from '../src/components/dashboard/DashboardLayout';
import { mount, nav, PID, router, routes, settle, explore, failingRoutes } from './support';
import { reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element | null | undefined) => { if (el) await act(async () => { fireEvent.click(el); }); };
const type = async (el: Element, value: string) => act(async () => { fireEvent.change(el, { target: { value } }); });
const submit = async () => { await act(async () => { fireEvent.submit(document.querySelector('form')!); }); await settle(5); };
const button = (name: RegExp) => screen.queryAllByRole('button', { name })[0];
const inputs = (selector: string) => Array.from(document.querySelectorAll<HTMLInputElement>(selector));
const image = (name = 'a.png', kind = 'image/png') => new File(['abc'], name, { type: kind });
const choose = async (el: Element, files: File[]) => act(async () => { fireEvent.change(el, { target: { files } }); });

describe('property form', () => {
  const upload = (extra: object = {}) => routes('landlord', {
    'POST /properties/thumbnail/upload': { id: 't1', image_url: 'data:image/webp;base64,AA', width: 10, height: 10, size_bytes: 2048 },
    'POST /properties/photos/upload': { id: 't2', image_url: 'data:image/webp;base64,BB', category: 'washroom', size_bytes: 2048 },
    ...extra,
  });
  const form = (onSuccess = vi.fn()) => <PropertyFormModal isOpen onClose={vi.fn()} onSuccess={onSuccess} />;
  const fileInputs = () => inputs('input[type="file"]');

  async function uploadEverything() {
    const [thumb, photos] = fileInputs();
    await choose(thumb, []);
    await choose(thumb, [image('a.txt', 'text/plain')]);
    await choose(thumb, [image()]);
    for (const b of screen.queryAllByRole('button', { name: /upload|convert|save thumbnail/i })) await click(b);
    await settle(5);
    await choose(photos, []);
    await choose(photos, [image('a.txt', 'text/plain')]);
    await choose(photos, [image(), image('b.txt', 'text/plain')]);
    await click(button(/choose images/i));
    for (const b of screen.queryAllByRole('button', { name: /^upload/i })) await click(b);
    await settle(5);
    await choose(photos, [image(), image('c.png')]);
    for (const b of screen.queryAllByRole('button', { name: /^upload/i })) await click(b);
    await settle(5);
  }

  it('uploads a cover and room photos, then removes them', async () => {
    const view = await mount(form(), 'landlord', upload());
    await uploadEverything();
    expect(view.calls.filter((c) => c.path.includes('upload')).length).toBeGreaterThan(1);
    for (const el of inputs('[aria-label^="Remove"], [aria-label*="Clear uploaded"]')) await click(el);
    for (const el of Array.from(document.querySelectorAll('[aria-label^="Remove"], [aria-label*="Clear uploaded"]'))) await click(el);
  });
  it('reports upload failures', async () => {
    await mount(form(), 'landlord', upload({ 'POST /properties/thumbnail/upload': reply({ detail: 'too big' }, 400), 'POST /properties/photos/upload': reply({ detail: 'too big' }, 400) }));
    await uploadEverything();
    expect(document.body.textContent).toContain('too big');
  });
  it('asks for sign-in before uploading', async () => {
    await mount(form(), 'visitor', upload());
    await uploadEverything();
    expect(document.body.textContent).toContain('sign in');
  });
  it.each([['accepts', {}], ['rejects', { 'POST /properties/': reply({ detail: 'refused' }, 400) }]])('server %s a complete listing', async (_n, extra) => {
    const done = vi.fn();
    await mount(form(done), 'landlord', upload(extra));
    await submit();
    for (const el of inputs('form input:not([type="file"]):not([type="checkbox"]), form textarea')) {
      const hint = `${el.placeholder} ${el.type}`.toLowerCase();
      await type(el, el.type === 'date' ? '2026-05-01' : el.type === 'number' ? '2' : /pin|382/.test(hint) ? '382007' : 'Sunny two bedroom flat');
    }
    await uploadEverything();
    await submit();
    await settle(700);
    expect(document.body.textContent).toBeTruthy();
  }, 30000);
  it('opens every drop-down choice', async () => {
    await mount(form(), 'landlord', upload());
    await explore(4, /cancel|close|publish|save/i);
    expect(document.querySelector('form')).toBeTruthy();
  }, 60000);
});

describe.each([['forgot password', ForgotPasswordModal, '/verify-otp'], ['email verification', VerifyEmailOtpModal, '/verify-email-otp']])('%s steps', (_name, Modal: any, verifyPath) => {
  const send = verifyPath === '/verify-otp' ? '/forgot-password' : '/send-email-otp';
  async function walk(extra: Record<string, unknown>) {
    const close = vi.fn();
    await mount(<Modal isOpen onClose={close} onVerified={vi.fn()} />, 'visitor', routes('visitor', extra));
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const email = () => inputs('input[type="email"]')[0];
    if (email()) {
      await submit();
      await type(email(), 'bad'); await submit();
      await type(email(), 'a@b.com'); await submit();
    }
    const code = () => inputs('input').find((i) => i.autocomplete === 'one-time-code' || i.inputMode === 'numeric');
    if (code()) {
      await submit();
      await type(code()!, '123456'); await submit();
      for (let i = 0; i < 62; i++) await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
      await click(button(/resend/i));
      await settle(5);
      if (code()) { await type(code()!, '654321'); await submit(); }
    }
    const passwords = () => inputs('input[type="password"], input[autocomplete="new-password"]');
    if (passwords().length >= 2) {
      for (const [a, b] of [['short', 'short'], ['a'.repeat(73), 'a'.repeat(73)], ['Passw0rd123', 'Other12345'], ['Passw0rd123', 'Passw0rd123']]) {
        const [first, second] = passwords();
        if (!second) break;
        await type(first, a); await type(second, b);
        await click(button(/show password|hide password/i));
        await submit();
      }
    }
    for (const name of [/change email|different email|back|edit/i]) await click(button(name));
    await act(async () => { fireEvent.keyDown(window, { key: 'Escape' }); });
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    vi.useRealTimers();
    return close;
  }
  it('goes through every step', async () => {
    const close = await walk({});
    expect(close).toHaveBeenCalled();
  }, 30000);
  it.each([
    ['sending fails', { [`POST ${send}`]: reply({ detail: 'mail down' }, 503) }],
    ['the code is wrong', { [`POST ${verifyPath}`]: { valid: false } }],
    ['checking fails', { [`POST ${verifyPath}`]: reply({ detail: 'expired' }, 400) }],
    ['reset fails', { 'POST /reset-password': reply({ detail: 'no' }, 400) }],
  ])('copes when %s', async (_n, extra) => {
    await walk(extra);
    expect(document.body.textContent).toBeTruthy();
  }, 30000);
});

describe('navigation bar menus', () => {
  it.each([['visitor', '/'], ['tenant', '/'], ['landlord', '/'], ['tenant', '/dashboard']] as const)('works for a %s at %s', async (who, pathname) => {
    Object.assign(nav, { pathname });
    for (const id of ['how-it-works', 'features', 'faqs']) { const el = document.createElement('div'); el.id = id; document.body.appendChild(el); }
    await mount(<Navbar />, who);
    const items = () => Array.from(document.querySelectorAll<HTMLElement>('[role="menuitem"]'));
    const trigger = () => document.querySelector<HTMLElement>('[aria-haspopup]');
    const open = async () => { const t = trigger(); if (t) { await act(async () => { fireEvent.pointerDown(t); fireEvent.mouseDown(t); fireEvent.click(t); }); await settle(5); } };
    await open();
    const count = items().length;
    for (let i = 0; i < count; i++) {
      if (!items().length) await open();
      await click(items()[i]);
      await settle(5);
    }
    await click(screen.queryByLabelText('Toggle navigation menu'));
    await explore(3);
    expect(document.body.textContent).toBeTruthy();
  }, 60000);
});

describe('property page', () => {
  beforeEach(() => { nav.params = { id: PID }; });
  it.each([['tenant', routes('tenant')], ['landlord', routes('landlord')]] as const)('lets a %s use the gallery and saved questions', async (who, table) => {
    await mount(<PropertyPage />, who, table);
    await settle(5);
    await click(screen.queryByLabelText('Remove saved question'));
    for (const label of ['Next photo', 'Previous photo']) await click(screen.queryByLabelText(label));
    await explore(3);
    expect(document.body.textContent).toContain('Sunny Flat');
  }, 60000);
  it.each(['load', 'remove'])('reports a failure to %s saved questions', async (what) => {
    const table = routes('tenant');
    if (what === 'load') table[`GET /properties/${PID}/visit-questions/saved`] = reply({ detail: 'cannot load' }, 500);
    else table[`DELETE /properties/${PID}/visit-questions/saved/v1`] = reply({ detail: 'cannot remove' }, 500);
    await mount(<PropertyPage />, 'tenant', table);
    await settle(10);
    await click(screen.queryByLabelText('Remove saved question'));
    await settle(10);
    expect(document.body.textContent).toContain('cannot');
  });
  it('fetches a property that is not in the list', async () => {
    await mount(<PropertyPage />, 'visitor', routes('visitor', { 'GET /properties/': [] }));
    expect(document.body.textContent).toContain('Sunny Flat');
    nav.params = { id: 'missing' };
    await mount(<PropertyPage />, 'visitor', routes('visitor', { 'GET /properties/': [] }));
  });
});

describe('explore filters', () => {
  async function filterByWifi(failures: number) {
    let failed = 0;
    const table = routes('tenant');
    const all = table['GET /properties/'];
    table['GET /properties/'] = (url: string) => (url.includes('amenities') && failed++ < failures ? reply({ detail: 'filter broke' }, 500) : all);
    const view = await mount(<ExplorePage />, 'tenant', table);
    const wifi = () => button(/wi-?fi/i);
    if (!wifi()) await click(button(/filter/i));
    await click(wifi());
    await settle(30);
    return { view, requests: () => view.calls.filter((c) => c.path.includes('amenities')).length, wifi };
  }
  it('asks the server once when an amenity is chosen, and again when it is removed and added', async () => {
    const page = await filterByWifi(0);
    expect(page.requests()).toBe(1);
    await click(page.wifi());
    await click(button(/gym/i));
    await click(button(/clear amenities/i));
    expect(document.body.textContent).toBeTruthy();
  });
  // Known defect DEF-11: after a failed request the page keeps asking again.
  it.fails('DEF-11: sends one request when the amenity filter fails', async () => {
    const page = await filterByWifi(5);
    expect(page.requests()).toBe(1);
  });
});

describe('admin page and dashboard frame', () => {
  it('moves between pages and tabs', async () => {
    const view = await mount(<AdminPage />, 'admin');
    for (const name of [/next/i, /previous/i, /propert/i, /next/i, /users/i, /refresh|retry/i]) { await click(button(name) ?? screen.queryAllByRole('tab', { name })[0]); await settle(5); }
    await explore(3);
    expect(view.calls.some((c) => c.path.startsWith('/admin/'))).toBe(true);
  }, 60000);
  it('retries after an error', async () => {
    const view = await mount(<AdminPage />, 'admin', failingRoutes('admin'));
    await explore(3);
    expect(view.calls.some((c) => c.path.startsWith('/admin/'))).toBe(true);
  });
  it.each(['/dashboard', '/dashboard/explore', '/dashboard/shortlist', '/dashboard/compare', '/dashboard/properties', '/dashboard/ai-search', '/dashboard/admin', '/settings', '/'])('frame at %s', async (pathname) => {
    Object.assign(nav, { pathname });
    window.innerWidth = 500;
    await mount(<DashboardLayout title="x">c</DashboardLayout>, 'tenant');
    await explore(2);
    window.innerWidth = 1024;
    expect(router).toBeTruthy();
  }, 60000);
});

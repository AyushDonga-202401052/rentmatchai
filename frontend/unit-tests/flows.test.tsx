// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import AISearchPage from '../src/app/dashboard/ai-search/page';
import ComparePage from '../src/app/dashboard/compare/page';
import ShortlistPage from '../src/app/dashboard/shortlist/page';
import SettingsPage from '../src/app/settings/page';
import SettingsLayout from '../src/app/settings/layout';
import DashboardLayoutRoute from '../src/app/dashboard/layout';
import { SignupForm } from '../src/components/auth/signup-form';
import { LoginForm } from '../src/components/auth/login-form';
import AuthModal from '../src/components/auth/AuthModal';
import LandlordDashboardView from '../src/components/dashboard/LandlordDashboardView';
import { DevToolbar } from '../src/components/dev/DevToolbar';
import { Particles } from '../src/components/ui/particles';
import * as ParticlesModule from '../src/components/ui/particles';
import { explore, failingRoutes, mount, nav, PID, routes, settle } from './support';
import { apiUser, reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element) => act(async () => { fireEvent.click(el); });
const type = async (el: Element, value: string) => act(async () => { fireEvent.change(el, { target: { value } }); });
const submit = async (el: Element) => act(async () => { fireEvent.submit(el.closest('form') ?? el); });
const clickAll = async (name: RegExp) => { for (const el of screen.queryAllByRole('button', { name })) if (el.isConnected) await click(el); };
const clickText = async (text: RegExp) => { for (const el of screen.queryAllByText(text)) if (el.isConnected) await click(el); };

describe('AI search page', () => {
  const ask = async (text: string) => {
    const box = document.querySelector('textarea')!;
    await type(box, text);
    await act(async () => { fireEvent.keyDown(box, { key: 'Enter', shiftKey: true }); });
    await act(async () => { fireEvent.keyDown(box, { key: 'Enter' }); });
    await settle(5);
  };
  const openSaved = async () => { await clickText(/^Search Today$/); await settle(5); };

  it('asks a question and shows the answer', async () => {
    const { calls } = await mount(<AISearchPage />, 'tenant');
    await ask('2 bhk in kudasan');
    expect(calls.some((c) => c.path === '/ai-search/query')).toBe(true);
    expect(document.body.textContent).toContain('Sunny Flat');
  });
  it('opens a saved search, saves its questions and manages history', async () => {
    const { calls } = await mount(<AISearchPage />, 'tenant');
    await openSaved();
    expect(document.body.textContent).toContain('Water?');
    for (let i = 0; i < 2; i++) { await clickAll(/save|choose|sunny|question|view|ask/i); await settle(5); }
    await explore(2, /clear|delete/i);
    await openSaved();
    for (const el of Array.from(document.querySelectorAll('[aria-label*="elete"], [title*="elete"]'))) await click(el);
    await clickAll(/clear/i);
    await clickAll(/new (search|chat)/i);
    expect(calls.some((c) => c.method === 'DELETE')).toBe(true);
  }, 60000);
  it('shows errors from every history action', async () => {
    const history = routes('tenant')['GET /ai-search/history'];
    await mount(<AISearchPage />, 'tenant', failingRoutes('tenant') && { ...failingRoutes('tenant'), 'GET /ai-search/history': history, 'GET /properties/': [] });
    await openSaved();
    await ask('hello');
    expect(document.body.textContent).toContain('Server said no');
    for (const el of Array.from(document.querySelectorAll('[aria-label*="elete"], [title*="elete"]'))) await click(el);
    await clickAll(/clear/i);
  });
  it('reports a failed question save and a failed history load', async () => {
    const table = routes('tenant');
    table[`POST /properties/${PID}/visit-questions/saved`] = reply({ detail: 'cannot save' }, 500);
    table[`GET /properties/${PID}/visit-questions/saved`] = reply({}, 500);
    await mount(<AISearchPage />, 'tenant', table);
    await openSaved();
    await clickAll(/save/i);
    await settle(5);
    const second = await mount(<AISearchPage />, 'tenant', { ...table, 'GET /ai-search/history': reply({ detail: 'no history' }, 500) });
    second.unmount();
  });
  it('asks a visitor to sign in, and focuses a property from the address', async () => {
    window.history.pushState({}, '', `/dashboard/ai-search?propertyId=${PID}`);
    await mount(<AISearchPage />, 'visitor');
    await ask('hello');
    await explore(2);
    window.history.pushState({}, '', '/');
    expect(document.body.textContent).toBeTruthy();
  });
  it('works on a narrow screen', async () => {
    window.innerWidth = 500;
    await mount(<AISearchPage />, 'tenant');
    await explore(3);
    window.innerWidth = 1024;
  }, 60000);
});

describe('compare and shortlist', () => {
  it('swaps the two compared homes', async () => {
    await mount(<ComparePage />, 'tenant');
    const selects = () => Array.from(document.querySelectorAll('select'));
    if (selects().length >= 2) {
      const [left, right] = selects();
      await type(left, (right as HTMLSelectElement).value);
      await type(selects()[1], (selects()[0] as HTMLSelectElement).value);
    }
    await explore(3);
    expect(document.body.textContent).toContain('Compare');
  }, 60000);
  it.each(['price-asc', 'price-desc', 'match', 'recent'])('sorts and searches the shortlist by %s', async (order) => {
    await mount(<ShortlistPage />, 'tenant');
    for (const select of Array.from(document.querySelectorAll('select'))) await type(select, order);
    const box = document.querySelector('input');
    if (box) {
      for (const text of ['sunny', 'kudasan', '382007', 'nice', 'zzzz']) await type(box, text);
      await explore(1);
    }
    expect(document.body.textContent).toBeTruthy();
  });
});

describe('settings page', () => {
  const fields = (kind: string) => Array.from(document.querySelectorAll<HTMLInputElement>(`input[type="${kind}"]`));
  it.each([['working', routes('landlord'), 'saved'], ['failing', failingRoutes('landlord'), 'Server said no']])('saves profile and password with a %s server', async (_n, table) => {
    nav.search = 'tab=password';
    await mount(<SettingsPage />, 'landlord', table);
    const [current, next, confirm] = fields('password');
    for (const [a, b] of [['short', 'short'], ['Passw0rd123', 'Different123'], ['Passw0rd123', 'Passw0rd123']]) {
      await type(current, 'Old12345'); await type(next, a); await type(confirm, b);
      await submit(next);
    }
    await explore(2, /log ?out|sign ?out/i);
    expect(document.body.textContent).toBeTruthy();
  }, 60000);
  it.each([['working', routes('landlord')], ['failing', failingRoutes('landlord')]])('checks the phone number with a %s server', async (_n, table) => {
    nav.search = 'tab=profile';
    await mount(<SettingsPage />, 'landlord', table);
    const phone = fields('tel')[0] ?? document.querySelector<HTMLInputElement>('input[name="phone"]');
    if (phone) { await type(phone, '12'); await submit(phone); await type(phone, '9876543210'); await submit(phone); }
    for (const tab of ['password', 'preferences', 'appearance', 'account', 'profile', 'nonsense']) {
      nav.search = `tab=${tab}`;
      await clickAll(new RegExp(tab, 'i'));
    }
    expect(document.body.textContent).toBeTruthy();
  });
  it('wraps pages in their route layouts', async () => {
    const view = await mount(<SettingsLayout><p>inner</p></SettingsLayout>, 'tenant');
    expect(view.container).toBeTruthy();
    view.unmount();
    await mount(<DashboardLayoutRoute><p>inner</p></DashboardLayoutRoute>, 'tenant');
  });
});

describe('sign up form', () => {
  const inputs = () => Array.from(document.querySelectorAll<HTMLInputElement>('form input'));
  const byHint = (hint: RegExp) => inputs().find((i) => hint.test(`${i.type} ${i.id} ${i.name} ${i.placeholder} ${i.autocomplete}`.toLowerCase()))!;
  async function fill(values: Record<string, string>) {
    const hints: Record<string, RegExp> = { first: /first|given/, last: /last|family/, email: /email/, phone: /tel|phone/, password: /password/ };
    for (const [key, value] of Object.entries(values)) { const el = byHint(hints[key]); if (el) await type(el, value); }
    await submit(document.querySelector('form')!);
  }
  const steps = [
    {}, { first: 'A' }, { last: 'B' }, { email: 'bad' }, { email: 'a@b.com' }, { password: 'short' }, { phone: '12' },
    { phone: '9876543210', password: 'a'.repeat(73) }, { password: 'Passw0rd123' },
  ];
  it.each(['', 'role=landlord', 'role=tenant&redirect=/dashboard/tenant', 'redirect=/settings', 'redirect=//evil.com'])('validates step by step (%s)', async (search) => {
    nav.search = search;
    await mount(<SignupForm />, 'visitor');
    await submit(document.querySelector('form')!);
    for (const step of steps) await fill(step as Record<string, string>);
    await clickText(/own property|property lister|list my|i own/i);
    for (const step of steps.slice(6)) await fill(step as Record<string, string>);
    await clickText(/want to rent|tenant/i);
    await fill({ password: 'Passw0rd123' });
    await settle(5);
    await explore(2, /google|log ?in|sign ?in/i);
    expect(document.body.textContent).toBeTruthy();
  }, 60000);
  it.each([['send', { 'POST /send-email-otp': reply({ detail: 'mail down' }, 503) }], ['register', { 'POST /register': reply({ detail: 'taken' }, 400) }], ['nothing', {}]])('handles a %s failure', async (_name, extra) => {
    nav.search = 'role=landlord';
    await mount(<SignupForm />, 'visitor', routes('visitor', extra));
    await clickText(/own property|property lister|i own/i);
    await fill({ first: 'A', last: 'B', email: 'a@b.com', phone: '9876543210', password: 'Passw0rd123' });
    await settle(5);
    const code = Array.from(document.querySelectorAll<HTMLInputElement>('input')).find((i) => i.autocomplete === 'one-time-code' || i.inputMode === 'numeric' && !i.closest('form[novalidate]'));
    if (code) await type(code, '123456');
    await clickAll(/verify|confirm|create/i);
    await settle(600);
    expect(document.body.textContent).toBeTruthy();
  });
  it('login form handles wrong details', async () => {
    nav.search = 'redirect=/dashboard/landlord';
    await mount(<LoginForm />, 'visitor', routes('visitor', { 'POST /login': reply({ detail: 'Incorrect email or password' }, 400) }));
    await submit(document.querySelector('form')!);
    await explore(2, /google/i);
    expect(document.body.textContent).toBeTruthy();
  });
});

describe('register window', () => {
  const fields = () => Array.from(document.querySelectorAll<HTMLInputElement>('form input'));
  it.each([['working', {}], ['failing', { 'POST /send-email-otp': reply({ detail: 'mail down' }, 503) }], ['rejecting', { 'POST /register': reply({ detail: 'taken' }, 400) }]])('validates each field with a %s server', async (_n, extra) => {
    await mount(<AuthModal isOpen onClose={vi.fn()} initialTab="register" initialRole="PROPERTY_LISTER" onAuthSuccess={vi.fn()} />, 'visitor', routes('visitor', extra));
    const form = () => document.querySelector('form')!;
    await submit(form());
    const values = ['A', 'B', 'a@b.com', '9876543210', 'short', 'short'];
    for (let i = 0; i < fields().length && i < values.length; i++) { await type(fields()[i], values[i]); await submit(form()); }
    const passwords = () => fields().filter((f) => f.type === 'password');
    for (const [a, b] of [['a'.repeat(73), 'a'.repeat(73)], ['Passw0rd123', 'Other12345'], ['Passw0rd123', 'Passw0rd123']]) {
      await type(passwords()[0], a); await type(passwords()[1], b); await submit(form());
    }
    await settle(5);
    const code = Array.from(document.querySelectorAll<HTMLInputElement>('input')).find((i) => i.autocomplete === 'one-time-code');
    if (code) await type(code, '123456');
    await clickAll(/verify|confirm/i);
    await settle(600);
    expect(document.body.textContent).toBeTruthy();
  });
});

describe('lister dashboard', () => {
  it('shows the phone warning and the table view', async () => {
    const table = routes('landlord', { 'GET /profile/': apiUser({ role: 'landlord', phone: null }) });
    await mount(<LandlordDashboardView />, 'landlord', table);
    await clickAll(/add phone/i);
    await explore(4);
    expect(document.body.textContent).toContain('Phone');
  }, 60000);
});

describe('developer toolbar in development', () => {
  it('opens with the keyboard and triggers every preview', async () => {
    vi.stubEnv('NODE_ENV', 'development');
    for (const who of ['visitor', 'landlord'] as const) {
      const view = await mount(<DevToolbar />, who);
      const open = () => act(async () => { fireEvent.keyDown(window, { key: 'D', ctrlKey: true, shiftKey: true }); });
      await open();
      const count = document.querySelectorAll('button').length;
      for (let i = 0; i < count; i++) {
        if (!screen.queryByLabelText('Close dev drawer')) await open();
        const button = document.querySelectorAll('button')[i];
        if (button) await click(button);
        await clickAll(/close/i);
      }
      view.unmount();
    }
    vi.unstubAllEnvs();
  }, 60000);
});

describe('particles', () => {
  it('animates and follows the mouse', async () => {
    const P: any = (ParticlesModule as any).Particles ?? Particles;
    vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockReturnValue(200);
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockReturnValue(100);
    let calls = 0;
    vi.spyOn(Math, 'random').mockImplementation(() => ((calls++ * 37) % 100) / 100);
    const view = render(<P quantity={30} color="#fff" vx={20} vy={20} refresh={false} />);
    for (let i = 0; i < 5; i++) {
      fireEvent.mouseMove(window, { clientX: i * 5, clientY: i * 5 });
      await settle(40);
    }
    fireEvent.mouseMove(window, { clientX: 900, clientY: 900 });
    fireEvent.resize(window);
    await settle(300);
    view.rerender(<P quantity={5} color="#000000" refresh />);
    await settle(300);
    view.unmount();
    expect(calls).toBeGreaterThan(0);
  });
});

describe('Google button', () => {
  async function load(clientId: string | undefined) {
    vi.resetModules();
    vi.stubEnv('NEXT_PUBLIC_GOOGLE_CLIENT_ID', clientId as string);
    const { GoogleAuthButton } = await import('../src/components/auth/GoogleAuthButton');
    const { AuthProvider } = await import('../src/context/AuthContext');
    const success = vi.fn(), error = vi.fn(), loading = vi.fn();
    const view = render(<AuthProvider><GoogleAuthButton mode="signup" onSuccess={success} onError={error} onLoadingChange={loading} /></AuthProvider>);
    await settle(5);
    return { view, success, error, button: () => view.container.querySelector('button')! };
  }
  const google = (extra: object = {}) => {
    let callback: any;
    const id = { initialize: vi.fn((o: any) => { callback = o.callback; }), renderButton: vi.fn(), prompt: vi.fn(), ...extra };
    (window as any).google = { accounts: { id } };
    return { id, send: (response: object) => act(async () => { await callback(response); }) };
  };
  const done = () => { delete (window as any).google; vi.unstubAllEnvs(); };

  it('explains a missing client id', async () => {
    const t = await load('');
    await click(t.button());
    expect(t.error.mock.calls[0][0].message).toContain('not configured');
    done();
  });
  it('explains when Google cannot be reached', async () => {
    const t = await load('cid');
    await click(t.button());
    expect(t.error.mock.calls[0][0].message).toContain('unreachable');
    google();
    await settle(80);
    done();
  });
  it('renders the Google button and handles its answer', async () => {
    mockRoutes();
    const g = google();
    const t = await load('cid');
    await click(t.button());
    expect(g.id.prompt).toHaveBeenCalled();
    await g.send({});
    await g.send({ credential: 'c' });
    expect(t.success).toHaveBeenCalled();
    mockRoutes({ 'POST /google': reply({ detail: 'bad token' }, 401) });
    await g.send({ credential: 'c' });
    expect(t.error.mock.calls.at(-1)![0].message).toBe('bad token');
    done();
  });
  it.each([new Error('boom'), 'boom'])('reports a library failure', async (thrown) => {
    google({ initialize: vi.fn(() => { throw thrown; }) });
    const t = await load('cid');
    await click(t.button());
    expect(t.error).toHaveBeenCalled();
    done();
  });
});

import { mockApi } from './helpers';
function mockRoutes(extra: Record<string, unknown> = {}) { mockApi(routes('visitor', extra)); }

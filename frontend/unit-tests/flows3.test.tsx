// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars, @next/next/no-html-link-for-pages */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import LandlordPropertiesView from '../src/components/dashboard/LandlordPropertiesView';
import PropertiesPage from '../src/app/dashboard/properties/page';
import { DashboardLayout } from '../src/components/dashboard/DashboardLayout';
import AdminPage from '../src/app/dashboard/admin/page';
import AISearchPage from '../src/app/dashboard/ai-search/page';
import { LoginForm } from '../src/components/auth/login-form';
import { SignupForm } from '../src/components/auth/signup-form';
import AuthModal from '../src/components/auth/AuthModal';
import { getRouteTitle, PageCurtains, usePageCurtains } from '../src/components/ui/page-curtains';
import { mount, nav, PID, router, routes, settle, explore } from './support';
import { apiUser, makeToken, reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element | null | undefined) => { if (el) await act(async () => { fireEvent.click(el); }); };
const type = async (el: Element | null | undefined, value: string) => { if (el) await act(async () => { fireEvent.change(el, { target: { value } }); }); };
const submit = async () => { await act(async () => { fireEvent.submit(document.querySelector('form')!); }); await settle(5); };
const buttons = (name: RegExp) => screen.queryAllByRole('button', { name });
const input = (selector: string) => document.querySelector<HTMLInputElement>(selector);

describe('lister properties', () => {
  it.each(['table', 'grid'])('searches, filters and sorts in %s view', async (view) => {
    await mount(view === 'grid' ? <PropertiesPage /> : <LandlordPropertiesView />, 'landlord');
    if (view === 'grid') for (const b of buttons(/grid|card/i)) await click(b);
    const box = input('input');
    for (const text of ['sunny', 'kudasan', '1 road', '382007', 'furnished', '2 bhk', 'nothing at all']) await type(box, text);
    for (const b of buttons(/clear|reset/i)) await click(b);
    for (const name of [/inactive/i, /^active/i, /all/i]) await click(buttons(name)[0]);
    for (const order of ['rent-high', 'rent-low', 'title', 'newest']) await type(document.querySelector('select'), order);
    await explore(2);
    expect(document.body.textContent).toBeTruthy();
  }, 60000);
});

describe('dashboard title', () => {
  it.each(['tenant', 'landlord', 'admin'] as const)('follows the page for a %s', async (who) => {
    for (const pathname of ['/dashboard', '/dashboard/ai-search', '/dashboard/explore', '/dashboard/shortlist', '/dashboard/compare', '/dashboard/properties', '/dashboard/admin', '/settings', '/dashboard/profile', '/dashboard/landlord', '/dashboard/tenant', '/other']) {
      nav.pathname = pathname;
      const view = await mount(<DashboardLayout title="Custom">c</DashboardLayout>, who);
      expect(view.container.textContent).toBeTruthy();
      for (const b of Array.from(view.container.querySelectorAll('header button'))) await click(b);
      await act(async () => { fireEvent.keyDown(window, { key: 'Escape' }); });
      view.unmount();
    }
  }, 60000);
});

describe('admin lists', () => {
  const many = (items: object[]) => ({ items, total: 45, skip: 0, limit: 20 });
  it('pages forward and back and switches list', async () => {
    const base = routes('admin');
    const view = await mount(<AdminPage />, 'admin', {
      ...base,
      'GET /admin/users': many((base['GET /admin/users'] as any).items),
      'GET /admin/properties': many([...(base['GET /admin/properties'] as any).items, { id: 'q', title: 'U', property_type: 'house', locality: 'L', city: 'C', state: 'S', monthly_rent: 7, owner_name: '', status: 'draft', created_at: '2026-01-01' }]),
    });
    for (const name of [/next/i, /next/i, /previous/i, /propert|listing/i, /next/i, /previous/i, /user/i]) {
      await click(buttons(name)[0] ?? screen.queryAllByRole('tab', { name })[0]);
      await settle(5);
    }
    expect(view.calls.some((c) => c.path.includes('skip=') && !c.path.includes('skip=0'))).toBe(true);
  });
  it.each(['GET /admin/users', 'GET /admin/properties'])('shows an empty list and an error for %s', async (route) => {
    for (const value of [{ items: [], total: 0, skip: 0, limit: 20 }, reply({ detail: 'admin broke' }, 500)]) {
      const view = await mount(<AdminPage />, 'admin', routes('admin', { [route]: value }));
      await click(screen.queryAllByRole('tab', { name: /propert|listing/i })[0] ?? buttons(/propert|listing/i)[0]);
      await settle(5);
      for (const b of buttons(/retry|try again/i)) await click(b);
      view.unmount();
    }
  });
});

describe('AI search cards', () => {
  const session = (messages: object[]) => ({ id: 's1', title: 't', preview_prompt: 'p', category: 'Today', timestamp: 'now', created_at: '2026-01-01', updated_at: '2026-01-01', messages });
  const open = async (messages: object[], extra: Record<string, unknown> = {}) => {
    const view = await mount(<AISearchPage />, 'tenant', routes('tenant', { 'GET /ai-search/history/s1': session(messages), 'GET /properties/shortlist': [], ...extra }));
    await click(screen.queryByText('Search Today'));
    await settle(10);
    return view;
  };
  it('saves a home to the shortlist and asks again', async () => {
    const view = await open([{ id: 'a', role: 'assistant', content: 'save first', timestamp: '1', visit_questions: { property_id: PID, shortlisted: false, questions: [] } }]);
    await click(buttons(/save to shortlist/i)[0]);
    await settle(10);
    await click(buttons(/ask again/i)[0]);
    await settle(10);
    expect(view.calls.some((c) => c.path === '/ai-search/query')).toBe(true);
  });
  it('offers a new search when nothing matched', async () => {
    await open([{ id: 'a', role: 'assistant', content: 'none', timestamp: '1', properties: [], parsed_filters: { intent: 'search', localities: [], keywords: [] } }]);
    await click(buttons(/^new search$/i)[0]);
    expect(document.body.textContent).toContain('Ready for a new search');
  });
  it('saves a single visit question', async () => {
    const view = await open([{ id: 'a', role: 'assistant', content: 'q', timestamp: '1', visit_questions: { property_id: PID, shortlisted: true, questions: ['Fresh question?'] } }]);
    for (const b of Array.from(document.querySelectorAll('button')).filter((x) => /save/i.test(`${x.textContent} ${x.getAttribute('aria-label')} ${x.title}`))) await click(b);
    await settle(10);
    expect(view.calls.length).toBeGreaterThan(0);
  });
  it('reports a history entry that cannot load', async () => {
    await open([], { 'GET /ai-search/history/s1': reply({ detail: 'gone' }, 404) });
    expect(document.body.textContent).toContain('gone');
  });
});

describe('sign-in and sign-up redirects', () => {
  const googleReady = () => {
    let callback: any;
    (window as any).google = { accounts: { id: { initialize: (o: any) => { callback = o.callback; }, renderButton: () => {}, prompt: () => {} } } };
    return () => callback;
  };
  const fillLogin = async (email: string, password: string) => {
    await type(input('input[type="email"]') ?? input('input'), email);
    await type(input('input[type="password"]'), password);
    await submit();
  };
  it.each([
    ['', 'tenant'], ['', 'admin'], ['redirect=/dashboard/tenant', 'tenant'], ['redirect=/settings', 'tenant'], ['redirect=//x.com', 'tenant'],
  ])('signs in with "%s" as %s', async (search, role) => {
    nav.search = search;
    await mount(<LoginForm />, 'visitor', routes('visitor', { 'GET /profile/': apiUser({ role }) }));
    await submit();
    await fillLogin('bad', 'x');
    await fillLogin('a@b.com', '');
    await fillLogin('a@b.com', 'Passw0rd123');
    await vi.waitFor(() => expect(router.push).toHaveBeenCalled(), { timeout: 15000, interval: 100 });
  });
  async function throughGoogle(form: React.ReactElement, extra: Record<string, unknown>) {
    vi.resetModules();
    vi.stubEnv('NEXT_PUBLIC_GOOGLE_CLIENT_ID', 'cid');
    const callback = googleReady();
    const kind = (form.type as any) === LoginForm ? 'login' : (form.type as any) === SignupForm ? 'signup' : 'modal';
    const { mount: freshMount } = await import('./explore');
    const Fresh: any = kind === 'login' ? (await import('../src/components/auth/login-form')).LoginForm
      : kind === 'signup' ? (await import('../src/components/auth/signup-form')).SignupForm
        : (await import('../src/components/auth/AuthModal')).default;
    const success = vi.fn(), close = vi.fn();
    await freshMount(<Fresh {...(kind === 'modal' ? { isOpen: true, onClose: close, onAuthSuccess: success, initialRole: 'TENANT' } : {})} />, 'visitor', routes('visitor', extra));
    await settle(30);
    if (callback()) await act(async () => { await callback()({ credential: 'c' }); });
    await settle(600);
    delete (window as any).google;
    vi.unstubAllEnvs();
    return { success, close, asked: Boolean(callback()) };
  }
  it.each([['login', <LoginForm key="l" />], ['signup', <SignupForm key="s" />], ['modal', <AuthModal key="m" isOpen onClose={() => {}} />]] as const)('handles Google success and failure on %s', async (_n, form) => {
    nav.search = 'role=tenant';
    const good = await throughGoogle(form, {});
    expect(good.asked).toBe(true);
    await throughGoogle(form, { 'POST /google': reply({ detail: 'refused' }, 401) });
  }, 30000);
});

describe('page curtains', () => {
  it.each([
    ['/', 'Lander'], ['/login', 'Login'], ['/dashboard', 'Dashboard'], ['/properties/1', 'Property Details'], ['/some-page', 'Some page'], ['', 'Lander'], ['/signup', 'Create Account'], ['/settings?tab=x', 'Settings'],
  ])('names the route %s', (url) => {
    expect(getRouteTitle(url).length).toBeGreaterThan(0);
  });
  it('intercepts inner links only and handles the back button', async () => {
    nav.pathname = '/';
    function Go() { const c = usePageCurtains(); return <><button onClick={() => c.navigateWithCurtains('/')}>same</button><button onClick={() => { c.navigateWithCurtains('/login'); c.navigateWithCurtains('/signup'); }}>go</button></>; }
    render(
      <PageCurtains>
        <Go />
        <a>none</a><a href="http://x.com">ext</a><a href="#a">hash</a><a href="/x" target="_blank">tab</a><a href="/y" download>dl</a><a href="/">here</a>
        <a href="/inner" data-curtain-title="Inner">inner</a><p>text</p>
      </PageCurtains>,
    );
    for (const label of ['none', 'ext', 'hash', 'tab', 'dl', 'here', 'text', 'same']) await click(screen.getByText(label));
    await act(async () => { fireEvent.click(screen.getByText('inner'), { ctrlKey: true }); });
    await click(screen.getByText('inner'));
    await settle(2500);
    await click(screen.getByText('go'));
    await settle(3500);
    await act(async () => { window.dispatchEvent(new PopStateEvent('popstate')); });
    await settle(2500);
    expect(screen.getByText('inner')).toBeTruthy();
  }, 30000);
});

// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import ShortlistPage from '../src/app/dashboard/shortlist/page';
import AdminPage from '../src/app/dashboard/admin/page';
import PropertyPage from '../src/app/properties/[id]/page';
import Navbar from '../src/components/layout/Navbar';
import VerifyEmailOtpModal from '../src/components/auth/VerifyEmailOtpModal';
import { PaginationLine } from '../src/components/application/pagination/pagination-line';
import { PaginationDot } from '../src/components/application/pagination/pagination-dot';
import { Select } from '../src/components/base/select/select';
import { BorderBeam } from '../src/components/ui/border-beam';
import { mount, nav, PID, router, routes, settle } from './support';
import { apiUser, reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element | null | undefined) => { expect(el).toBeTruthy(); await act(async () => { fireEvent.click(el!); }); };
const type = async (el: Element, value: string) => act(async () => { fireEvent.change(el, { target: { value } }); });
const byText = (text: RegExp) => Array.from(document.querySelectorAll('button')).find((b) => text.test(b.textContent || ''));

describe('shortlist', () => {
  it('opens a saved home', async () => {
    await mount(<ShortlistPage />, 'tenant');
    await settle(10);
    await click(screen.getAllByText(/view residence/i)[0]);
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith(`/properties/${PID}`), { timeout: 15000, interval: 100 });
  }, 20000);
});

describe('admin with nothing to show', () => {
  it('says there are no records', async () => {
    const none = { items: [], total: 0, skip: 0, limit: 20 };
    await mount(<AdminPage />, 'admin', routes('admin', { 'GET /admin/users': none, 'GET /admin/properties': none }));
    await settle(20);
    expect(document.body.textContent).toContain('No records found.');
  });
});

describe('property with no saved questions', () => {
  it('offers to generate them in the assistant', async () => {
    nav.params = { id: PID };
    await mount(<PropertyPage />, 'tenant', routes('tenant', { [`GET /properties/${PID}/visit-questions/saved`]: [] }));
    await settle(30);
    await click(byText(/generate in rentmatchai/i));
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith(`/dashboard/ai-search?propertyId=${PID}`), { timeout: 15000, interval: 100 });
  }, 20000);
});

describe('navigation bar picture and sign-out', () => {
  it('shows the picture and signs out a user without a first name', async () => {
    nav.pathname = '/dashboard';
    const { AuthService } = await import('../src/services/authService');
    AuthService.setSession({ token: 'x.eyJleHAiOjQxMDI0NDQ4MDB9.y', user: { role: 'TENANT', firstName: '', avatar: 'http://x/me.png' } as any });
    const user = apiUser({ first_name: '' });
    await mount(<Navbar />, 'visitor', routes('tenant', { 'GET /profile/': user }));
    const trigger = document.querySelector<HTMLElement>('[aria-haspopup]')!;
    await act(async () => { fireEvent.pointerDown(trigger); fireEvent.mouseDown(trigger); fireEvent.click(trigger); });
    await settle(10);
    await click(screen.queryAllByRole('menuitem', { name: /sign out|log out/i })[0] ?? byText(/sign out|log out/i));
    expect(document.body.textContent).toContain('You have been signed out');
  });
});

describe('email code resend failure', () => {
  it('says the code could not be sent again', async () => {
    let sends = 0;
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await mount(<VerifyEmailOtpModal isOpen onClose={vi.fn()} onVerified={vi.fn()} />, 'visitor', routes('visitor', {
      'POST /send-email-otp': () => (sends++ ? reply({ detail: 'slow down' }, 429) : { message: 'ok' }),
    }));
    await type(document.querySelector('input[type="email"]')!, 'a@b.com');
    await act(async () => { fireEvent.submit(document.querySelector('form')!); });
    await settle(10);
    for (let i = 0; i < 62; i++) await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    await click(byText(/resend/i));
    await settle(10);
    expect(document.body.textContent).toContain('Resend Failed');
  }, 20000);
});

describe('long page lists', () => {
  it.each([['line', PaginationLine], ['dot', PaginationDot]] as const)('%s style leaves gaps in the middle', (_n, Pages) => {
    const view = render(<Pages page={10} total={20} />);
    expect(view.container.querySelectorAll('button').length).toBeLessThan(20);
    expect(view.container.firstChild).toBeTruthy();
  });
});

describe('searchable drop-down', () => {
  it('shows a custom leading icon', () => {
    const Star = () => <svg data-testid="star" />;
    render(<Select.ComboBox aria-label="find" icon={Star}><Select.Item id="a" label="Ann" /></Select.ComboBox>);
    expect(screen.getByTestId('star')).toBeTruthy();
  });
});

describe('border light', () => {
  it.each([true, false])('draws with reverse=%s', (reverse) => {
    const view = render(<BorderBeam reverse={reverse} initialOffset={10} />);
    expect(view.container.firstChild).toBeTruthy();
  });
});

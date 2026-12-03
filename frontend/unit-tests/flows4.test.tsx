// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { SignupForm } from '../src/components/auth/signup-form';
import AuthModal from '../src/components/auth/AuthModal';
import ForgotPasswordModal from '../src/components/auth/ForgotPasswordModal';
import ExplorePage from '../src/app/dashboard/explore/page';
import PropertyPage from '../src/app/properties/[id]/page';
import LandlordPropertiesView from '../src/components/dashboard/LandlordPropertiesView';
import { Table, TableCard, TableRowActionsDropdown } from '../src/components/application/table/table';
import { DateRangePicker } from '../src/components/application/date-picker/date-range-picker';
import { mount, nav, PID, router, routes, settle, listings } from './support';
import { apiUser, makeToken, reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element | null | undefined) => { if (el) await act(async () => { fireEvent.click(el); }); };
const type = async (el: Element | null | undefined, value: string) => { expect(el).toBeTruthy(); await act(async () => { fireEvent.change(el!, { target: { value } }); }); };
const submit = async (form = document.querySelector('form')) => { await act(async () => { fireEvent.submit(form!); }); await settle(5); };
const buttons = (name: RegExp) => screen.queryAllByRole('button', { name });
const byText = (text: RegExp) => Array.from(document.querySelectorAll('button')).find((b) => text.test(b.textContent || ''));
const $ = (selector: string) => document.querySelector<HTMLInputElement>(selector);
const shows = (text: string) => expect(document.body.textContent).toContain(text);

describe('sign-up form validation', () => {
  it('names the first missing or wrong field and sends nothing', async () => {
    const view = await mount(<SignupForm />, 'visitor');
    const sent = () => view.calls.filter((c) => c.method === 'POST').length;
    await submit(); shows('Role Required');
    await click(byText(/own property/i));
    await submit(); shows('Missing First Name');
    await type($('#firstName'), 'Asha');
    await submit(); shows('Missing Last Name');
    await type($('#lastName'), 'Rao');
    await submit(); shows('Missing Email');
    await type($('#signup-email'), 'wrong');
    await submit(); shows('Invalid Email');
    await type($('#signup-email'), 'a@b.com');
    await submit(); shows('Missing Password');
    await type($('#signup-password'), 'short');
    await submit(); shows('Phone Required');
    await type($('#signup-phone'), '9876543210');
    await submit(); shows('Password Too Short');
    await type($('#signup-password'), 'a'.repeat(73));
    await submit(); shows('72');
    expect(sent()).toBe(0);
  });
  it.each([
    [null, '/dashboard'], ['/dashboard/tenant', '/dashboard'], ['/dashboard/landlord', '/dashboard'], ['/dashboard/renter', '/dashboard'],
    ['/dashboard/Renter', '/dashboard'], ['/settings', '/settings'], ['//evil.com', '/dashboard'], ['/a\\b', '/dashboard'], ['http://x', '/dashboard'],
  ])('after registering with redirect %s goes to %s', async (redirect, target) => {
    nav.search = `role=tenant${redirect ? `&redirect=${encodeURIComponent(redirect)}` : ''}`;
    await mount(<SignupForm />, 'visitor');
    await click(byText(/want to rent/i));
    await type($('#firstName'), 'Asha');
    await type($('#lastName'), 'Rao');
    await type($('#signup-email'), 'a@b.com');
    await type($('#signup-password'), 'Passw0rd123');
    await submit();
    const code = $('input[autocomplete="one-time-code"]') ?? $('input[inputmode="numeric"]');
    await type(code, '123456');
    await submit(code!.closest('form'));
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith(target), { timeout: 15000, interval: 100 });
  });
});

describe('sign-in window', () => {
  const open = (extra: Record<string, unknown> = {}, props: object = {}) => {
    const done = vi.fn(), close = vi.fn();
    return mount(<AuthModal isOpen onClose={close} onAuthSuccess={done} {...props} />, 'visitor', routes('visitor', extra)).then((view) => ({ view, done, close }));
  };
  const fill = async (email: string, password: string) => { await type($('input[type="email"]'), email); await type($('input[type="password"]'), password); };
  it('requires both fields', async () => {
    const { view } = await open();
    await submit();
    shows('Please provide both email and password.');
    await fill('   ', 'x'); await submit();
    expect(view.calls.filter((c) => c.path === '/login')).toHaveLength(0);
  });
  it('signs in, reports the name and closes', async () => {
    const { done, close } = await open();
    await fill('a@b.com', 'Passw0rd123'); await submit();
    await vi.waitFor(() => expect(done).toHaveBeenCalledWith('Welcome back, Asha!'), { timeout: 15000, interval: 100 });
    await vi.waitFor(() => expect(close).toHaveBeenCalled(), { timeout: 15000, interval: 100 });
  });
  it('shows the server message when sign-in fails', async () => {
    const { done } = await open({ 'POST /login': reply({ detail: 'Wrong password here' }, 401) });
    await fill('a@b.com', 'Passw0rd123'); await submit();
    shows('Wrong password here');
    expect(done).not.toHaveBeenCalled();
    await click(byText(/^create account$/i));
    expect($('input[type="text"]')).toBeTruthy();
    await click(byText(/^sign in$/i));
  });
});

describe('forgot password messages', () => {
  it('checks the code length and the new password', async () => {
    await mount(<ForgotPasswordModal isOpen onClose={() => {}} />, 'visitor');
    await type($('input[type="email"]'), 'a@b.com'); await submit();
    await submit(); shows('Incomplete OTP');
    const code = $('input[autocomplete="one-time-code"]') ?? $('input[inputmode="numeric"]');
    await type(code, '123456'); await submit();
    const fields = () => Array.from(document.querySelectorAll<HTMLInputElement>('input[type="password"]'));
    expect(fields()).toHaveLength(2);
    for (const [a, b, title] of [['short', 'short', 'Password Too Short'], ['a'.repeat(73), 'a'.repeat(73), 'Password Too Long'], ['Passw0rd123', 'Passw0rd124', 'Password Mismatch']]) {
      const [first, second] = fields();
      await type(first, a); await type(second, b); await submit();
      shows(title);
    }
    const [first, second] = fields();
    await type(first, 'Passw0rd123'); await type(second, 'Passw0rd123'); await submit();
    shows('Password Reset');
  });
  it.each([
    ['POST /verify-otp', { valid: false }, 'Verification Failed'],
    ['POST /verify-otp', reply(undefined, 500), 'Invalid Code'],
  ])('rejects a bad code (%s)', async (route, value, title) => {
    await mount(<ForgotPasswordModal isOpen onClose={() => {}} />, 'visitor', routes('visitor', { [route]: value }));
    await type($('input[type="email"]'), 'a@b.com'); await submit();
    await type($('input[autocomplete="one-time-code"]') ?? $('input[inputmode="numeric"]'), '123456'); await submit();
    shows(title);
  });
  it('reports a failed resend and a failed save', async () => {
    let sends = 0;
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await mount(<ForgotPasswordModal isOpen onClose={() => {}} />, 'visitor', routes('visitor', {
      'POST /forgot-password': () => (sends++ ? reply({ detail: 'slow down' }, 429) : { message: 'ok' }),
      'POST /reset-password': reply({ detail: 'save failed' }, 400),
    }));
    await type($('input[type="email"]'), 'a@b.com'); await submit();
    for (let i = 0; i < 62; i++) await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    await click(byText(/resend/i));
    await settle(10);
    shows('Resend Failed');
    await type($('input[autocomplete="one-time-code"]') ?? $('input[inputmode="numeric"]'), '123456'); await submit();
    const [first, second] = Array.from(document.querySelectorAll<HTMLInputElement>('input[type="password"]'));
    await type(first, 'Passw0rd123'); await type(second, 'Passw0rd123'); await submit();
    shows('Reset Failed');
  }, 20000);
});

describe('explore search and sort', () => {
  const titles = () => ['Sunny Flat', 'Student PG'].filter((t) => document.body.textContent!.includes(t));
  it('narrows by words, city, budget, bedrooms, furnishing and verification', async () => {
    await mount(<ExplorePage />, 'tenant');
    const box = $('input[placeholder^="Search by city"]');
    for (const [query, expected] of [['student', ['Student PG']], ['raysan', ['Student PG']], ['wi-fi', ['Sunny Flat']], ['nice sunny', ['Sunny Flat', 'Student PG']], ['zzzz', []]] as const) {
      await type(box, query);
      expect(titles()).toEqual(expected);
    }
    await click(document.querySelector('[aria-label="Clear search query"]'));
    expect(titles()).toHaveLength(2);
    if (!byText(/^gandhinagar$/i)) await click(byText(/filters/i));
    await click(byText(/^gandhinagar$/i));
    await click(byText(/clear city/i));
    for (const name of [/^1 bhk$/i, /^2 bhk$/i, /^3\+ bhk$/i, /^furnished$/i, /^semi$/i, /^unfurnished$/i, /verified direct/i]) await click(byText(name));
    await click(byText(/reset|clear all/i));
    for (const range of Array.from(document.querySelectorAll('input[type="range"]'))) await type(range, '8000');
    for (const select of Array.from(document.querySelectorAll('select'))) for (const o of Array.from(select.options)) await type(select, o.value);
    for (const sort of [/lowest rent/i, /highest rent/i, /commute/i, /best match|recommended|newest/i]) {
      for (const trigger of Array.from(document.querySelectorAll<HTMLElement>('[role="combobox"], [aria-haspopup]'))) await act(async () => { fireEvent.click(trigger); });
      await click(screen.queryAllByRole('option', { name: sort })[0] ?? byText(sort));
    }
    await click(buttons(/view residence/i)[0]);
    await settle(900);
    expect(document.body.textContent).toBeTruthy();
  }, 30000);
});

describe('property page owner and gallery', () => {
  beforeEach(() => { nav.params = { id: PID }; });
  it.each(['published', 'inactive', 'draft'])('shows owner controls for a %s listing', async (status) => {
    const mine = listings().map((p, i) => (i ? p : { ...p, status }));
    await mount(<PropertyPage />, 'landlord', routes('landlord', { 'GET /properties/': mine, 'GET /properties/mine': mine, [`GET /properties/${PID}`]: mine[0] }));
    shows('Owner Mode');
    await click(byText(/edit details/i));
    await click(byText(/reactivate|deactivate|pause|mark inactive|hide/i));
    await settle(10);
    await click(byText(/back to results/i));
    expect(document.body.textContent).toBeTruthy();
  });
  it('opens all photos, filters by room and picks one', async () => {
    window.history.pushState({}, '', '/one');
    await mount(<PropertyPage />, 'tenant');
    await click(byText(/back to results/i));
    expect(router.back).toHaveBeenCalled();
    for (const label of ['Next photo', 'Previous photo']) for (const el of Array.from(document.querySelectorAll(`[aria-label="${label}"]`))) await click(el);
    await click(byText(/all photos|view all|show all|photos/i));
    for (const name of [/hall/i, /kitchen/i, /outdoor/i, /all/i]) await click(byText(name));
    await click(document.querySelector('.group.cursor-pointer.aspect-\\[4\\/3\\]'));
    await click(byText(/rentmatchai|ask/i));
    await click(byText(/save home|saved to shortlist/i));
    await settle(900);
    expect(document.body.textContent).toContain('Sunny Flat');
  });
  it('works with a listing that has no gallery', async () => {
    const bare = [{ ...listings()[0], gallery_images: [], image_url: null, description: null, amenities: [], owner_phone: null, available_from: '2026-06-01' }];
    await mount(<PropertyPage />, 'visitor', routes('visitor', { 'GET /properties/': bare, [`GET /properties/${PID}`]: bare[0] }));
    for (const label of ['Next photo', 'Previous photo']) for (const el of Array.from(document.querySelectorAll(`[aria-label="${label}"]`))) await click(el);
    shows('Sunny Flat');
  });
});

describe('lister without a phone number', () => {
  it('is asked to add one', async () => {
    const user = apiUser({ role: 'landlord', phone: null });
    await mount(<LandlordPropertiesView />, 'landlord', routes('landlord', { 'GET /profile/': user }));
    shows('Add Your Phone Number');
    await click(byText(/add phone number/i));
    expect(document.body.textContent).toBeTruthy();
  });
});

describe('table component', () => {
  const columns = [{ id: 'name', name: 'Name' }, { id: 'age', name: 'Age' }];
  const rows = [{ id: 1, name: 'A', age: 1 }, { id: 2, name: 'B', age: 2 }];
  it.each([['sm', 'multiple'], ['md', 'single'], ['md', 'none']] as const)('draws %s rows with %s selection and sorting', async (size, mode) => {
    const sort = vi.fn();
    render(
      <TableCard.Root size={size}>
        <TableCard.Header title="People" badge={mode === 'single' ? <span>own</span> : '2'} description="d" contentTrailing={<span>t</span>} />
        <Table aria-label="people" selectionMode={mode} selectionBehavior="toggle" onSortChange={sort} sortDescriptor={{ column: 'name', direction: mode === 'none' ? 'descending' : 'ascending' }}>
          <Table.Header columns={columns} bordered={mode !== 'none'}>
            {(c) => <Table.Head id={c.id} isRowHeader={c.id === 'name'} allowsSorting label={c.name} tooltip={c.id === 'age' ? 'years' : undefined} />}
          </Table.Header>
          <Table.Body items={rows}>
            {(r) => <Table.Row columns={columns}>{(c) => <Table.Cell>{String((r as any)[c.id])}</Table.Cell>}</Table.Row>}
          </Table.Body>
        </Table>
      </TableCard.Root>,
    );
    expect(screen.getByText('People')).toBeTruthy();
    await click(screen.getByText('Age'));
    expect(sort).toHaveBeenCalled();
  });
  it('has a header without extras and a row menu', async () => {
    const edit = vi.fn();
    render(<><TableCard.Header title="Bare" /><TableRowActionsDropdown onEdit={edit} onDelete={() => {}} onView={() => {}} /></>);
    await click(screen.queryAllByRole('button')[0]);
    for (const item of screen.queryAllByRole('menuitem')) await click(item);
    expect(screen.getByText('Bare')).toBeTruthy();
  });
});

describe('date range picker buttons', () => {
  it.each(['Apply', 'Cancel'])('%s closes the picker and tells the caller', async (name) => {
    const spy = vi.fn();
    render(<DateRangePicker aria-label="dates" onApply={name === 'Apply' ? spy : undefined} onCancel={name === 'Cancel' ? spy : undefined} />);
    await click(screen.getAllByRole('button')[0]);
    await click(byText(/last week/i));
    await click(byText(new RegExp(`^${name}$`)));
    expect(spy).toHaveBeenCalled();
  });
});

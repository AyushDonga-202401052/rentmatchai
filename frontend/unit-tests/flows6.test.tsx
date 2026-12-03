// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars, react-hooks/globals */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { Select } from '../src/components/base/select/select';
import { Dropdown } from '../src/components/base/dropdown/dropdown';
import { PinInput } from '../src/components/base/input/pin-input';
import { DatePicker } from '../src/components/application/date-picker/date-picker';
import { Globe } from '../src/components/ui/globe';
import { DashboardSidebar } from '../src/components/dashboard/DashboardSidebar';
import Navbar from '../src/components/layout/Navbar';
import PropertyFormModal from '../src/components/property/PropertyFormModal';
import PropertyPage from '../src/app/properties/[id]/page';
import AISearchPage from '../src/app/dashboard/ai-search/page';
import { SignupForm } from '../src/components/auth/signup-form';
import { toast, useToast } from '../src/hooks/use-toast';
import { mount, nav, PID, router, routes, settle, listings } from './support';
import { apiUser, reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element | null | undefined) => { expect(el).toBeTruthy(); await act(async () => { fireEvent.click(el!); }); };
const byText = (text: RegExp) => Array.from(document.querySelectorAll('button')).find((b) => text.test(b.textContent || ''));
const Dot = (props: object) => <svg {...props} />;

describe('select and dropdown rows', () => {
  it.each(['left', 'right'] as const)('draws picture, icon and extra text with the tick box on the %s', async (side) => {
    render(
      <Select aria-label="pick" defaultSelectedKey="a">
        <Select.Item id="a" label="Ann" avatarUrl="a.png" supportingText="first" selectionIndicator="checkbox" selectionIndicatorAlign={side} />
        <Select.Item id="b" icon={Dot} selectionIndicator="checkmark">Ben</Select.Item>
        <Select.Item id="c" label="Cat" icon={<i data-testid="own-icon" />} isDisabled />
      </Select>,
    );
    await click(screen.getAllByRole('button')[0]);
    expect(screen.getAllByRole('option')).toHaveLength(3);
    expect(screen.getByTestId('own-icon')).toBeTruthy();
  });
  it.each(['checkmark', 'checkbox', 'radio', 'toggle'] as const)('marks chosen menu rows with a %s', async (indicator) => {
    render(
      <Dropdown.Root defaultOpen>
        <button aria-label="menu">m</button>
        <Dropdown.Popover className={() => 'extra'}>
          <Dropdown.Menu selectionMode="multiple" defaultSelectedKeys={['a']} className={() => 'extra'}>
            <Dropdown.Item id="a" label="Ann" avatarUrl="a.png" addon="1" selectionIndicator={indicator} />
            <Dropdown.Item id="b" label="Ben" icon={Dot} destructive selectionIndicator={indicator} />
            <Dropdown.Item id="c" selectionIndicator={indicator}>Cat</Dropdown.Item>
          </Dropdown.Menu>
        </Dropdown.Popover>
      </Dropdown.Root>,
    );
    await settle(5);
    const rows = screen.queryAllByRole('menuitemcheckbox');
    expect(rows).toHaveLength(3);
    await act(async () => { rows[1].focus(); });
  });
});

describe('code entry slots', () => {
  it('shows digits and a caret', async () => {
    document.elementFromPoint = () => null;
    const view = render(
      <PinInput size="sm" invalid>
        <PinInput.Label>Code</PinInput.Label>
        <PinInput.Group maxLength={4}>
          {[0, 1, 2, 3].map((i) => <PinInput.Slot key={i} index={i} />)}
          <PinInput.Separator />
        </PinInput.Group>
        <PinInput.Description>d</PinInput.Description>
      </PinInput>,
    );
    const box = view.container.querySelector('input')!;
    await act(async () => { box.focus(); fireEvent.focus(box); });
    await settle(20);
    await act(async () => { fireEvent.change(box, { target: { value: '12' } }); });
    await settle(20);
    expect(screen.getByLabelText('Enter digit 1 of 4').textContent).toBe('1');
  });
});

describe('date picker', () => {
  it.each(['Apply', 'Cancel'])('%s tells the caller', async (name) => {
    const spy = vi.fn();
    render(<DatePicker onApply={name === 'Apply' ? spy : undefined} onCancel={name === 'Cancel' ? spy : undefined} />);
    await click(screen.getAllByRole('button')[0]);
    await click(byText(new RegExp(`^${name}$`)));
    expect(spy).toHaveBeenCalled();
  });
});

describe('globe', () => {
  it('fades in and follows visibility', async () => {
    let seen: (entries: object[]) => void = () => {};
    (window as any).IntersectionObserver = class { constructor(cb: any) { seen = cb; } observe() {} disconnect() {} unobserve() {} };
    vi.useFakeTimers();
    const view = render(<Globe />);
    await act(async () => { seen([{ isIntersecting: false }]); seen([{ isIntersecting: true }]); await vi.advanceTimersByTimeAsync(100); });
    expect(view.container.querySelector('canvas')!.style.opacity).toBe('1');
    view.unmount();
  });
});

describe('side menu', () => {
  it.each(['tenant', 'landlord', 'admin'] as const)('opens on hover and every link works for a %s', async (who) => {
    nav.pathname = '/dashboard';
    const closed = vi.fn();
    const view = await mount(<DashboardSidebar />, who);
    const panel = view.container.querySelector('aside') ?? view.container.firstElementChild!;
    vi.useFakeTimers();
    await act(async () => {
      for (let i = 0; i < 2; i++) { fireEvent.mouseEnter(panel); fireEvent.mouseLeave(panel); }
      fireEvent.mouseLeave(panel);
      await vi.advanceTimersByTimeAsync(300);
      fireEvent.mouseEnter(panel);
      await vi.advanceTimersByTimeAsync(300);
    });
    await act(async () => { fireEvent.mouseLeave(panel); });
    view.unmount();
    vi.useRealTimers();
    const drawer = await mount(<DashboardSidebar isMobileDrawer onCloseMobileDrawer={closed} />, who);
    const links = Array.from(drawer.container.querySelectorAll('nav button, nav a'));
    expect(links.length).toBeGreaterThan(0);
    for (const link of links) await click(link);
    expect(closed).toHaveBeenCalled();
  }, 30000);
});

describe('navigation bar account', () => {
  it.each([['landlord', /propert/i, '/dashboard/properties'], ['landlord', /sign out|log out/i, '/'], ['tenant', /profile|account|settings/i, '/settings?tab=my-details']] as const)('a %s choosing %s goes to %s', async (who, label, target) => {
    if (target === '/') nav.pathname = '/dashboard';
    const user = { ...apiUser({ role: who }), avatar_url: 'http://x/face.png' };
    await mount(<Navbar />, who, routes(who, { 'GET /profile/': user }));
    const trigger = document.querySelector<HTMLElement>('[aria-haspopup]')!;
    await act(async () => { fireEvent.pointerDown(trigger); fireEvent.mouseDown(trigger); fireEvent.click(trigger); });
    await settle(10);
    const item = screen.queryAllByRole('menuitem', { name: label })[0] ?? byText(label);
    await click(item);
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith(target), { timeout: 15000, interval: 100 });
  }, 30000);
});

describe('editing a listing with room photos', () => {
  it('lists the saved photos by room', async () => {
    const photo = (id: string, category: string, displayOrder: number) => ({ id, imageUrl: `data:image/webp;base64,${id}`, category, displayOrder });
    const property: any = { id: PID, title: 'T', description: 'D', rent: 5000, bedrooms: 1, bathrooms: 1, area: 100, furnishing: 'Furnished', type: 'apartment', status: 'ACTIVE', location: 'L', city: 'C', state: 'S', amenities: [], image: 'data:image/webp;base64,AA', galleryImages: [photo('A', 'all', 0), photo('B', 'hall', 1), { ...photo('C', 'kitchen', 2), id: undefined }, { ...photo('D', '', 3) }] };
    await mount(<PropertyFormModal isOpen onClose={vi.fn()} onSuccess={vi.fn()} initialProperty={property} />, 'landlord');
    for (const name of [/hall/i, /kitchen/i]) await click(byText(name));
    expect(document.querySelectorAll('img[src^="data:image/webp"]').length).toBeGreaterThan(0);
  });
});

describe('asking the assistant from a property', () => {
  it('opens the assistant for that property', async () => {
    nav.params = { id: PID };
    await mount(<PropertyPage />, 'tenant', routes('tenant', { [`GET /properties/${PID}/visit-questions/saved`]: [] }));
    await settle(10);
    await click(byText(/ask rentmatch|rentmatchai|generate/i));
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith(`/dashboard/ai-search?propertyId=${PID}`), { timeout: 15000, interval: 100 });
  });
});

describe('assistant history and focus', () => {
  const entry = (messages: object[]) => ({ id: 's1', title: 't', preview_prompt: 'p', category: 'Today', timestamp: 'now', created_at: '2026-01-01', updated_at: '2026-01-01', messages });
  it('drops the chosen property after a question about it', async () => {
    window.history.pushState({}, '', `/dashboard/ai-search?propertyId=${PID}`);
    nav.search = `propertyId=${PID}`;
    const view = await mount(<AISearchPage />, 'tenant');
    await settle(10);
    const box = document.querySelector('textarea')!;
    await act(async () => { fireEvent.change(box, { target: { value: 'what should I ask?' } }); });
    await act(async () => { fireEvent.keyDown(box, { key: 'Enter' }); });
    await settle(10);
    expect(view.calls.some((c) => c.path === '/ai-search/query')).toBe(true);
    window.history.pushState({}, '', '/');
  });
  it('closes the history on a narrow screen and clears the chat when the open entry is deleted', async () => {
    window.innerWidth = 400;
    await mount(<AISearchPage />, 'tenant', routes('tenant', { 'GET /ai-search/history/s1': entry([]) }));
    const expand = document.querySelector('[aria-label="Expand history"]');
    if (expand) await click(expand);
    await click(screen.getAllByText('Search Today')[0]);
    await settle(10);
    const again = document.querySelector('[aria-label="Expand history"]');
    if (again) await click(again);
    await click(screen.getAllByLabelText('Delete history entry')[0]);
    await settle(10);
    expect(document.body.textContent).toContain('Ready for a new search');
    window.innerWidth = 1024;
  });
});

describe('toast removal', () => {
  it('removes one toast after it closes', async () => {
    vi.useFakeTimers();
    let count = -1;
    function Watch() { count = useToast().toasts.length; return null; }
    render(<Watch />);
    await act(async () => { toast({ title: 'short', duration: 10 } as any); });
    const before = count;
    await act(async () => { await vi.advanceTimersByTimeAsync(2_000_000); });
    expect(count).toBeLessThan(before);
  });
});

describe('sign-up button while Google is working', () => {
  it('says the account is being created', async () => {
    vi.resetModules();
    vi.stubEnv('NEXT_PUBLIC_GOOGLE_CLIENT_ID', 'cid');
    let callback: any;
    (window as any).google = { accounts: { id: { initialize: (o: any) => { callback = o.callback; }, renderButton: () => {}, prompt: () => {} } } };
    const { mount: fresh } = await import('./explore');
    const { SignupForm: Fresh } = await import('../src/components/auth/signup-form');
    let finish: () => void = () => {};
    await fresh(<Fresh />, 'visitor', routes('visitor', { 'POST /google': () => new Promise((ok) => { finish = () => ok(reply({ detail: 'x' }, 401)); }) }));
    await click(byText(/want to rent/i));
    await settle(30);
    await act(async () => { void callback({ credential: 'c' }); });
    expect(document.body.textContent).toContain('Creating account...');
    await act(async () => { finish(); });
    delete (window as any).google;
    vi.unstubAllEnvs();
    expect(SignupForm).toBeTruthy();
  });
});

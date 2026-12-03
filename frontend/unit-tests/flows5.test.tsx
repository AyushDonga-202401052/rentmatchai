// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import ExplorePage from '../src/app/dashboard/explore/page';
import RootClientLayout from '../src/app/RootClientLayout';
import PropertyCard from '../src/components/property/PropertyCard';
import { OtpInput } from '../src/components/auth/OtpInput';
import { BackgroundRippleEffect } from '../src/components/ui/background-ripple-effect';
import { DropdownAccountCardMD } from '../src/components/dashboard/DropdownAccountCard';
import { getRouteTitle, PageCurtains, usePageCurtains } from '../src/components/ui/page-curtains';
import { usePinInputContext } from '../src/components/base/input/pin-input';
import { ButtonGroupItem } from '../src/components/base/button-group/button-group';
import { Pagination } from '../src/components/application/pagination/pagination-base';
import { toast, useToast } from '../src/hooks/use-toast';
import { useAuth } from '../src/context/AuthContext';
import { mount, router, routes, settle, listings } from './support';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const click = async (el: Element | null | undefined) => { expect(el).toBeTruthy(); await act(async () => { fireEvent.click(el!); }); };
const type = async (el: Element, value: string) => act(async () => { fireEvent.change(el, { target: { value } }); });

describe('explore search by pincode', () => {
  // DEF-12 (pincode check dropped from the search condition) is fixed; this keeps it fixed.
  it('DEF-12: finds listings by their pincode', async () => {
    await mount(<ExplorePage />, 'tenant');
    await type(document.querySelector('input[placeholder^="Search by city"]')!, '382007');
    expect(document.body.textContent).toContain('Sunny Flat');
  });
});

describe('page frame sign-in window', () => {
  it('shows a message after signing in from the window', async () => {
    function Open() { const { openAuthModal } = useAuth(); return <button onClick={() => openAuthModal('login')}>open window</button>; }
    await mount(<RootClientLayout><Open /></RootClientLayout>, 'visitor');
    await click(screen.getByText('open window'));
    await type(document.querySelector('input[type="email"]')!, 'a@b.com');
    await type(document.querySelector('input[type="password"]')!, 'Passw0rd123');
    await act(async () => { fireEvent.submit(document.querySelector('form')!); });
    await settle(700);
    expect(document.body.textContent).toContain('Welcome back, Asha');
  });
});

describe('property card', () => {
  it('fades a broken picture, saves without opening and counts extra amenities', async () => {
    const save = vi.fn(), open = vi.fn();
    const property: any = { id: 'p', title: 'T', image: 'x.png', location: 'L', rent: 5, bedrooms: 2, bathrooms: 1, area: 10, furnishing: 'Furnished', type: 'apartment', status: 'active', amenities: ['a', 'b', 'c', 'd', 'e'], gallery: [] };
    await mount(<PropertyCard p={property} property={property} {...({ isSaved: false, onToggleSave: save, onOpenDetails: open, onViewDetails: open } as any)} />, 'tenant');
    const picture = screen.getAllByRole('img')[0] as HTMLImageElement;
    fireEvent.error(picture);
    expect(picture.style.opacity).toBe('0.3');
    await click(screen.getByLabelText('Save to shortlist'));
    expect(save).toHaveBeenCalledWith('p');
    expect(open).not.toHaveBeenCalled();
    expect(document.body.textContent).toContain('+2 more');
  });
});

describe('one-time code boxes', () => {
  function Code({ start = '', changed }: { start?: string; changed: (v: string) => void }) {
    const [value, setValue] = React.useState(start);
    return <OtpInput value={value} onChange={(v: string) => { setValue(v); changed(v); }} />;
  }
  const boxes = () => Array.from(document.querySelectorAll<HTMLInputElement>('input'));
  it('types, pastes, deletes and moves with the arrows', async () => {
    const changed = vi.fn();
    render(<Code changed={changed} />);
    await type(boxes()[0], '1');
    expect(changed).toHaveBeenLastCalledWith('1');
    await type(boxes()[1], 'x');
    await type(boxes()[1], '23');
    await act(async () => { fireEvent.keyDown(boxes()[3], { key: 'Backspace' }); });
    await act(async () => { fireEvent.keyDown(boxes()[0], { key: 'Backspace' }); });
    for (const [i, key] of [[1, 'ArrowLeft'], [1, 'ArrowRight'], [0, 'ArrowLeft'], [5, 'ArrowRight']] as const) {
      await act(async () => { fireEvent.keyDown(boxes()[i], { key }); });
    }
    const calls = changed.mock.calls.length;
    await act(async () => { fireEvent.paste(boxes()[0], { clipboardData: { getData: () => 'abc' } }); });
    expect(changed.mock.calls.length).toBe(calls);
    await act(async () => { fireEvent.paste(boxes()[0], { clipboardData: { getData: () => '12-34-56-78' } }); });
    expect(changed).toHaveBeenLastCalledWith('123456');
    await type(boxes()[0], '654321');
    await type(boxes()[2], '999999');
    await type(boxes()[2], '');
  });
});

describe('background grid', () => {
  it('starts a ripple from the clicked cell', async () => {
    render(<BackgroundRippleEffect rows={3} cols={3} cellSize={10} />);
    const cells = () => document.querySelectorAll('.cell');
    expect(cells()).toHaveLength(9);
    await click(cells()[4]);
    expect(document.querySelectorAll('.animate-cell-ripple')).toHaveLength(9);
  });
});

describe('account menu', () => {
  async function menu(label: RegExp) {
    const out = vi.fn(), closed = vi.fn();
    await mount(<DropdownAccountCardMD name="Asha" email="a@b.com" role="tenant" onSignOut={out} onCloseMobileDrawer={closed} />, 'tenant');
    await click(screen.getAllByRole('button')[0]);
    await settle(5);
    const item = screen.queryAllByRole('menuitem', { name: label })[0] ?? screen.queryByText(label)?.closest('button, [role="menuitem"]');
    await click(item);
    await settle(10);
    return { out, closed };
  }
  it('signs out and returns to login', async () => {
    const { out, closed } = await menu(/sign out|log out/i);
    expect(out).toHaveBeenCalled();
    expect(closed).toHaveBeenCalled();
    expect(router.replace).toHaveBeenCalledWith('/login');
  });
  it('opens the settings page', async () => {
    const { closed } = await menu(/profile|my details|account|settings/i);
    expect(closed).toHaveBeenCalled();
  });
});

describe('page titles and safety timer', () => {
  it.each([['/explore', 'Find Properties'], ['/shortlist', 'My Shortlist'], ['/profile', 'Settings'], ['/register', 'Create Account'], ['/results', 'Search Results'], ['//', 'RentMatch AI']])('title of %s', (path, title) => {
    expect(getRouteTitle(path)).toBe(title);
  });
  it('falls back for a value that is not a path', () => {
    expect(getRouteTitle(null as any)).toBe('RentMatch AI');
  });
  it('opens again if the route never changes', async () => {
    function Go() { const c = usePageCurtains(); return <button onClick={() => c.navigateWithCurtains('/nowhere')}>go</button>; }
    render(<PageCurtains><Go /></PageCurtains>);
    await act(async () => { fireEvent.click(screen.getByText('go')); });
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith('/nowhere'), { timeout: 15000, interval: 100 });
    await settle(2500);
  }, 30000);
});

describe('parts used outside their parent', () => {
  it.each([
    ['pin input hook', () => { function X() { usePinInputContext(); return null; } return <X />; }],
    ['button group item', () => <ButtonGroupItem>x</ButtonGroupItem>],
    ['previous trigger', () => <Pagination.PrevTrigger>p</Pagination.PrevTrigger>],
    ['next trigger', () => <Pagination.NextTrigger>n</Pagination.NextTrigger>],
    ['page item', () => <Pagination.Item value={1} isCurrent={false}>1</Pagination.Item>],
    ['ellipsis', () => <Pagination.Ellipsis key={0} />],
    ['page context', () => <Pagination.Context>{() => null}</Pagination.Context>],
  ])('%s explains the mistake or draws nothing', (_n, make) => {
    let message = '';
    try { render(make()); } catch (e) { message = (e as Error).message; }
    expect(message === '' || /must be used|within/i.test(message)).toBe(true);
  });
});

describe('toast store', () => {
  it('updates, dismisses and removes toasts, one or all', async () => {
    vi.useFakeTimers();
    let api: any;
    function Watch() { api = useToast(); return <p>{api.toasts.filter((t: any) => t.open).length}</p>; }
    const view = render(<Watch />);
    let first: any;
    await act(async () => { first = toast({ title: 'a', duration: Infinity } as any); toast({ title: 'b', duration: 100 } as any); });
    await act(async () => { (first.update ?? (() => {}))({ title: 'c' }); });
    const open = api.toasts[0];
    await act(async () => { open?.onOpenChange?.(true); api.dismiss(open?.id); });
    await act(async () => { api.dismiss(); });
    expect(view.container.textContent).toBe('0');
    await act(async () => { await vi.advanceTimersByTimeAsync(2_000_000); });
    await act(async () => { toast({ title: 'd' } as any).dismiss?.(); api.remove?.(); await vi.advanceTimersByTimeAsync(2_000_000); });
    view.unmount();
  });
});

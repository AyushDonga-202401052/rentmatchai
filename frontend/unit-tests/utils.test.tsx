// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any */
import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, renderHook, screen } from '@testing-library/react';
import * as lib from '../lib/utils';
import * as srcLib from '../src/lib/utils';
import { cx, sortCx } from '../src/utils/cx';
import { isClassComponent, isForwardRefComponent, isFunctionComponent, isReactComponent } from '../src/utils/is-react-component';
import { buildLandlordWhatsAppUrl, formatWhatsAppPhone } from '../src/utils/whatsapp';
import { useBreakpoint } from '../src/hooks/use-breakpoint';
import { useIsMobile } from '../src/hooks/use-mobile';
import { useResizeObserver } from '../src/hooks/use-resize-observer';
import { toast, useToast as useOldToast } from '../src/hooks/use-toast';
import { ToastProvider, useToast } from '../src/components/ui/notifications';

describe('formatWhatsAppPhone', () => {
  it.each([
    [null, null], ['', null], ['123', null], ['9876543210', '919876543210'], ['09876543210', '919876543210'],
    ['+91 98765-43210', '919876543210'], ['1234567', '1234567'],
  ])('%s becomes %s', (input, output) => expect(formatWhatsAppPhone(input)).toBe(output));
  it('builds a link with or without optional parts', () => {
    expect(buildLandlordWhatsAppUrl({ listerPhone: '' } as any)).toBeNull();
    const full = buildLandlordWhatsAppUrl({ listerPhone: '9876543210', rent: 15000, location: 'Koba', listerName: 'Om', title: 'T' } as any)!;
    expect(decodeURIComponent(full)).toContain('Hi Om');
    const bare = buildLandlordWhatsAppUrl({ listerPhone: '9876543210', title: 'T' } as any)!;
    expect(decodeURIComponent(bare)).toContain('Hi, I found');
  });
});

describe('component checks', () => {
  class Klass extends React.Component { render() { return null; } }
  const Fn = () => null;
  const Ref = React.forwardRef(function R() { return null; });
  it('recognises each kind', () => {
    expect([isFunctionComponent(Fn), isClassComponent(Klass), isForwardRefComponent(Ref)]).toEqual([true, true, true]);
    expect([isReactComponent(Fn), isReactComponent(Ref), isReactComponent(Klass), isReactComponent('x'), isReactComponent(null)]).toEqual([true, true, true, false, false]);
    expect(isClassComponent(Fn)).toBeFalsy();
    expect(isClassComponent('x')).toBe(false);
    expect(isForwardRefComponent(Fn)).toBe(false);
  });
});

describe('class and text helpers', () => {
  it('merges classes', () => {
    expect(cx('p-2', 'p-4')).toBe('p-4');
    expect(sortCx({ a: 'b' })).toEqual({ a: 'b' });
  });
  it.each(Object.entries({ root: lib, src: srcLib }))('%s utils', (_name, utils: any) => {
    expect(utils.cn('p-2', false, 'p-4')).toBe('p-4');
    utils.formatCurrency?.(1);
    utils.formatCurrency?.(1, 'INR', { maximumFractionDigits: 0 });
    utils.generateUniqueId?.();
    utils.generateUniqueId?.('a');
    if (utils.truncateText) {
      expect(utils.truncateText('abc', 5)).toBe('abc');
      expect(utils.truncateText('abcdef', 3)).toBe('abc...');
    }
    utils.formatDate?.(new Date(0));
    utils.formatDate?.(new Date(0), { month: 'long' });
  });
  it('debounce and throttle limit calls', () => {
    const utils: any = (lib as any).debounce ? lib : srcLib;
    if (!utils.debounce) return;
    vi.useFakeTimers();
    const a = vi.fn(); const b = vi.fn();
    const d = utils.debounce(a, 10); const t = utils.throttle(b, 10);
    d(); d(); t(); t();
    vi.advanceTimersByTime(20);
    t();
    expect(a).toHaveBeenCalledTimes(1);
    expect(b).toHaveBeenCalledTimes(2);
  });
});

describe('screen size hooks', () => {
  it('useBreakpoint follows the media query', () => {
    const view = renderHook(() => useBreakpoint('md'));
    expect(view.result.current).toBe(false);
    view.unmount();
  });
  it('useIsMobile follows the window width', () => {
    window.innerWidth = 500;
    const view = renderHook(() => useIsMobile());
    expect(view.result.current).toBe(true);
    act(() => { window.innerWidth = 1400; window.dispatchEvent(new Event('resize')); });
    expect(view.result.current).toBe(false);
  });
  it('useResizeObserver does nothing without an element', () => {
    renderHook(() => useResizeObserver({ ref: undefined, onResize: vi.fn() }));
  });
  it('useResizeObserver reports size changes', () => {
    const seen: any[] = [];
    vi.stubGlobal('ResizeObserver', class { constructor(public cb: any) { seen.push(this); } observe() {} unobserve() {} });
    const onResize = vi.fn();
    const ref = { current: document.createElement('div') };
    const view = renderHook(() => useResizeObserver({ ref, onResize }));
    seen[0].cb([]);
    seen[0].cb([{}]);
    expect(onResize).toHaveBeenCalledTimes(1);
    view.unmount();
  });
  it('useResizeObserver falls back to window resize', () => {
    const original = window.ResizeObserver;
    (window as any).ResizeObserver = undefined;
    const onResize = vi.fn();
    const ref = { current: document.createElement('div') };
    const view = renderHook(() => useResizeObserver({ ref, onResize }));
    window.dispatchEvent(new Event('resize'));
    expect(onResize).toHaveBeenCalled();
    view.unmount();
    window.ResizeObserver = original;
  });
});

describe('ToastProvider', () => {
  let api: ReturnType<typeof useToast>;
  function Grab() { api = useToast(); return null; }

  it('throws outside the provider', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() => renderHook(() => useToast())).toThrow();
  });
  it('shows, expands, acts on and dismisses notifications', () => {
    vi.useFakeTimers();
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockReturnValue(50);
    render(<ToastProvider visible={2}><Grab /></ToastProvider>);
    const click = vi.fn();
    act(() => {
      api.notify.success('s'); api.notify.error('e'); api.notify.info('i'); api.notify.alert('a');
      api.notify({ id: 'x', icon: 'update', title: 'U', actions: [{ label: 'Go', onClick: click }, { label: 'Later', muted: true }] });
      api.notify({ id: 'y', icon: <b>custom</b>, duration: Infinity });
      api.notify({ id: 'z', icon: undefined });
    });
    act(() => { vi.advanceTimersByTime(100); });
    const list = screen.getByLabelText('Notifications');
    fireEvent.mouseEnter(list); fireEvent.mouseLeave(list);
    fireEvent.focus(list); fireEvent.blur(list);
    fireEvent.mouseEnter(list);
    fireEvent.click(screen.getByText('Go'));
    expect(click).toHaveBeenCalled();
    fireEvent.mouseLeave(list);
    fireEvent.click(screen.getAllByLabelText('Dismiss notification')[0]);
    act(() => { api.dismiss('y'); });
    act(() => { vi.advanceTimersByTime(20000); });
    expect(screen.queryByText('e')).toBeNull();
  });
});

describe('older toast hook', () => {
  it('adds, updates and removes toasts', () => {
    vi.useFakeTimers();
    const view = renderHook(() => useOldToast());
    const changed = vi.fn();
    let first: any;
    act(() => { first = toast({ title: 'a', onOpenChange: changed }); });
    act(() => { first.update({ title: 'b' }); });
    expect(view.result.current.toasts[0].title).toBe('b');
    act(() => { view.result.current.toasts[0].onOpenChange!(true); view.result.current.toasts[0].onOpenChange!(false); });
    expect(changed).toHaveBeenCalledTimes(2);
    act(() => { first.dismiss(); vi.advanceTimersByTime(2000); });
    act(() => { for (const kind of ['default', 'destructive', 'success', 'warning', 'info'] as const) (toast as any)[kind]({ title: kind }); });
    act(() => { toast({ title: 'forever', duration: Infinity }); });
    const id = view.result.current.toasts[1].id;
    act(() => { view.result.current.dismiss(id); view.result.current.dismiss('none'); });
    act(() => { view.result.current.dismiss(); });
    act(() => { vi.advanceTimersByTime(10000); });
    view.unmount();
  });
});

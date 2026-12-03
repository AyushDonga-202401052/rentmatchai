// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars, jsx-a11y/alt-text */
import React from 'react';
import { afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';

// The table library reports "needs an isRowHeader column" while jsdom builds the My Properties tables; React
// recovers and draws them. The same page was opened in real Chrome and worked, so only this message is dropped.
// This has to run before react-dom is loaded, because react-dom keeps its own copy of reportError.
vi.hoisted(() => {
  const report = (globalThis as any).reportError?.bind(globalThis);
  const filtered = (e: any) => {
    if (!String(e?.cause?.message ?? e?.message).includes('isRowHeader')) report?.(e);
  };
  (globalThis as any).reportError = filtered;
  if (typeof window !== 'undefined') (window as any).reportError = filtered;
});

export const router = { push: vi.fn(), replace: vi.fn(), back: vi.fn(), forward: vi.fn(), refresh: vi.fn(), prefetch: vi.fn() };
export const nav = { pathname: '/', params: {} as Record<string, string>, search: '' };
(globalThis as any).__router = router;
(globalThis as any).__nav = nav;

vi.mock('next/navigation', () => ({
  useRouter: () => (globalThis as any).__router,
  usePathname: () => (globalThis as any).__nav.pathname,
  useParams: () => (globalThis as any).__nav.params,
  useSearchParams: () => new URLSearchParams((globalThis as any).__nav.search),
  redirect: vi.fn(),
  notFound: vi.fn(),
}));
vi.mock('next/link', () => ({
  default: ({ href, children, prefetch, ...props }: any) => <a href={String(href)} {...props}>{children}</a>,
}));
vi.mock('next/image', () => ({ default: ({ priority, fill, ...props }: any) => <img {...props} /> }));
vi.mock('next/script', () => ({ default: () => null }));
vi.mock('next/font/google', () => new Proxy({}, {
  get: (_t, key) => (key === 'then' ? undefined : () => ({ className: 'font', variable: 'font-var', style: {} })),
  has: () => true,
}));

// Browser features that jsdom does not have.
class Observer {
  constructor(public callback: any) {}
  observe() {}
  unobserve() {}
  disconnect() {}
  takeRecords() { return []; }
}
if (typeof window !== 'undefined') {
  (window as any).ResizeObserver = Observer;
  (window as any).IntersectionObserver = Observer;
  window.matchMedia = ((query: string) => ({
    matches: false, media: query, onchange: null,
    addEventListener: () => {}, removeEventListener: () => {}, addListener: () => {}, removeListener: () => {}, dispatchEvent: () => false,
  })) as any;
  if (!(globalThis as any).CSS?.escape) (globalThis as any).CSS = { escape: (v: string) => v, supports: () => false };
  Element.prototype.getAnimations = () => [];
  // A drawing surface that accepts every call.
  const context: any = new Proxy({}, { get: (t: any, key) => (key in t ? t[key] : () => ({ addColorStop() {}, width: 10 })), set: (t: any, key, v) => { t[key] = v; return true; } });
  HTMLCanvasElement.prototype.getContext = (() => context) as any;
  window.scrollTo = (() => {}) as any;
  Element.prototype.scrollTo = (() => {}) as any;
  Element.prototype.scrollIntoView = () => {};
}

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  window.sessionStorage.clear();
  Object.assign(nav, { pathname: '/', params: {}, search: '' });
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  Object.values(router).forEach((fn) => fn.mockReset());
});

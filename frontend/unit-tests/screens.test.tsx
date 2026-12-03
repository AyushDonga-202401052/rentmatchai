// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars */
import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { explore, failingRoutes, mount, nav, PID, routes, settle, type Who } from './support';

const pages = import.meta.glob('../src/app/**/page.tsx');
const dashboards = import.meta.glob('../src/components/dashboard/*.tsx');

const people: Who[] = ['visitor', 'tenant', 'landlord', 'admin'];

describe.each(Object.keys(pages))('page %s', (path) => {
  it.each(people)('can be used by a %s', async (who) => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const Page = ((await pages[path]()) as any).default;
    Object.assign(nav, { params: { id: PID }, pathname: path.replace('../src/app', '').replace('/page.tsx', '') || '/' });
    const { container } = await mount(<Page />, who);
    await explore(3);
    expect(container).toBeTruthy();
  }, 60000);

  it('copes with server errors', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const Page = ((await pages[path]()) as any).default;
    Object.assign(nav, { params: { id: PID } });
    const { container } = await mount(<Page />, 'landlord', failingRoutes('landlord'));
    await explore(2);
    expect(container).toBeTruthy();
  }, 60000);
});

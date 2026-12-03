// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars */
// Code that a user cannot reach today. It is run by forcing React state, so that it is at least known to draw.
import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render } from '@testing-library/react';
import LandlordDashboardView from '../src/components/dashboard/LandlordDashboardView';
import PropertiesPage from '../src/app/dashboard/properties/page';
import { mount, explore } from './support';

const flags = vi.hoisted(() => ({ table: false, wait: false }));

vi.mock('react', async (original) => {
  const actual: any = await original();
  const useState = (initial: unknown) => actual.useState(flags.table && initial === 'grid' ? 'table' : initial);
  return { ...actual, default: { ...actual, useState }, useState };
});
vi.mock('../src/components/dashboard/LandlordPropertiesView', () => ({
  default: () => { if (flags.wait) throw new Promise(() => {}); return <p>list</p>; },
}));

describe('code with no way in from the screen', () => {
  it('landlord dashboard table view (its view switch is never called)', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    flags.table = true;
    const view = await mount(<LandlordDashboardView />, 'landlord');
    expect(view.container.querySelector('table')).toBeTruthy();
    expect(view.container.textContent).toContain('Sunny Flat');
    for (const el of Array.from(view.container.querySelectorAll('table button, table a, table tr, table img'))) await act(async () => { fireEvent.click(el); });
    flags.table = false;
  }, 30000);
  it('loading skeleton of the properties page', () => {
    flags.wait = true;
    const view = render(<PropertiesPage />);
    expect(view.container.querySelectorAll('div').length).toBeGreaterThan(5);
    expect(view.container.textContent).not.toContain('list');
    flags.wait = false;
  });
});

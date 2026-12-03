// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, react-hooks/rules-of-hooks */
import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { act, renderHook, waitFor } from '@testing-library/react';
import { AuthProvider, useAuth } from '../src/context/AuthContext';
import { PropertyProvider, useProperty } from '../src/context/PropertyContext';
import { ToastProvider } from '../src/components/ui/notifications';
import { AuthService } from '../src/services/authService';
import { apiProperty, apiUser, makeToken, mockApi, reply } from './helpers';

const OWNER = apiUser().id;
const PROPERTY = apiProperty().id;
const MINE = apiProperty({ id: '44444444-4444-4444-4444-444444444444', owner_id: OWNER });

const wrapper = ({ children }: { children: React.ReactNode }) => (
  <ToastProvider><AuthProvider><PropertyProvider>{children}</PropertyProvider></AuthProvider></ToastProvider>
);
const both = () => ({ auth: useAuth(), property: useProperty() });

function signIn(role = 'tenant', phone: string | null = '9876543210') {
  AuthService.setSession({ token: makeToken(), user: { role: 'TENANT' } as any });
  return apiUser({ role, phone });
}

async function start(routes: Record<string, unknown> = {}) {
  const calls = mockApi({ 'GET /properties/': [apiProperty(), MINE], 'GET /properties/mine': [], 'GET /properties/shortlist': [], ...routes });
  const view = renderHook(both, { wrapper });
  await waitFor(() => expect(view.result.current.auth.loading).toBe(false));
  await waitFor(() => expect(view.result.current.property.propertiesLoading).toBe(false));
  return { calls, now: () => view.result.current, view };
}

describe('hooks outside their provider', () => {
  it.each([['useAuth', useAuth], ['useProperty', useProperty]])('%s throws', (_name, hook) => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() => renderHook(() => (hook as any)())).toThrow();
  });
});

describe('AuthProvider', () => {
  it('starts signed out and refuses profile changes', async () => {
    const { now } = await start();
    expect(now().auth.isAuthenticated).toBe(false);
    expect(now().auth.role).toBeNull();
    await expect(now().auth.updateProfile({})).rejects.toThrow('Not authenticated');
    await expect(now().auth.changePassword('a', 'b')).rejects.toThrow('Not authenticated');
  });
  it('opens and closes the sign-in window', async () => {
    const { now } = await start();
    act(() => now().auth.openAuthModal());
    expect(now().auth).toMatchObject({ isAuthModalOpen: true, authModalTab: 'login', authModalRole: 'TENANT' });
    act(() => now().auth.closeAuthModal());
    expect(now().auth.isAuthModalOpen).toBe(false);
  });
  it.each(['login', 'register', 'loginWithGoogle'] as const)('%s signs the user in, then logout clears it', async (way) => {
    const { now } = await start({ 'POST /login': { access_token: makeToken() }, 'POST /register': apiUser(), 'POST /google': { access_token: makeToken() }, 'GET /profile/': apiUser(), 'PUT /profile/': apiUser({ first_name: 'New' }), 'POST /profile/change-password': {} });
    await act(async () => {
      if (way === 'login') await now().auth.login('a@b.com', 'p');
      else if (way === 'register') await now().auth.register({ firstName: 'A', email: 'a@b.com', password: 'p', otp: '1' });
      else await now().auth.loginWithGoogle('g');
    });
    expect(now().auth.isTenant).toBe(true);
    await act(async () => { await now().auth.updateProfile({ firstName: 'New' }); });
    expect(now().auth.user?.firstName).toBe('New');
    await expect(now().auth.changePassword('a', 'b')).resolves.toBe(true);
    act(() => now().auth.logout());
    expect(now().auth.user).toBeNull();
  });
  it('clears the session when restoring throws', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    vi.spyOn(AuthService, 'restoreSession').mockRejectedValue(new Error('x'));
    const { now } = await start();
    expect(now().auth.user).toBeNull();
    expect(error).toHaveBeenCalled();
  });
  it('ignores a session that arrives after unmount', async () => {
    let done: (v: any) => void = () => {};
    vi.spyOn(AuthService, 'restoreSession').mockReturnValue(new Promise((r) => { done = r; }));
    mockApi({});
    const view = renderHook(() => useAuth(), { wrapper: AuthProvider });
    view.unmount();
    await act(async () => done({ token: 't', user: {} }));
  });
});

describe('PropertyProvider', () => {
  it('loads listings and shows only active ones as active', async () => {
    const { now } = await start({ 'GET /properties/': [apiProperty(), apiProperty({ id: 'z', status: 'draft' })] });
    expect(now().property.properties).toHaveLength(2);
    expect(now().property.activeProperties).toHaveLength(1);
  });
  it.each([[reply({ detail: 'boom' }, 500)], [() => { throw 'x'; }]])('reports a load failure', async (failure) => {
    const { now } = await start({ 'GET /properties/': failure });
    expect(now().property.toast?.title).toBe('Property Load Error');
  });
  it('keeps a visitor shortlist in the browser', async () => {
    window.localStorage.setItem('rentmatch-saved', '["a"]');
    const { now } = await start();
    expect(now().property.isSaved('a')).toBe(true);
    act(() => now().property.toggleSave('b'));
    expect(now().property.saved).toEqual(['a', 'b']);
    act(() => now().property.toggleSave('a'));
    expect(now().property.saved).toEqual(['b']);
    expect(now().property.toast?.type).toBe('info');
  });
  it.each(['{', '{"a":1}'])('ignores a damaged saved list %s', async (raw) => {
    window.localStorage.setItem('rentmatch-saved', raw);
    const { now } = await start();
    expect(now().property.saved).toEqual([]);
  });
  it('removes toasts after a few seconds or on request', async () => {
    const { now } = await start();
    act(() => now().property.showToast('hi', 'info'));
    act(() => now().property.clearToast());
    expect(now().property.toast).toBeNull();
    act(() => now().property.showToast('a', 'error', 'T'));
    act(() => now().property.showToast('b', 'info', 'T'));
    vi.useFakeTimers();
    act(() => now().property.showToast('c'));
    act(() => { vi.advanceTimersByTime(4000); });
    expect(now().property.toast).toBeNull();
  });
  it('syncs the browser shortlist once after sign-in', async () => {
    window.localStorage.setItem('rentmatch-saved', JSON.stringify([PROPERTY, 'not-an-id']));
    const user = signIn();
    const { now, calls } = await start({ 'GET /profile/': user, 'POST /properties/shortlist/sync': [PROPERTY] });
    await waitFor(() => expect(now().property.saved).toEqual([PROPERTY]));
    expect(calls.some((c) => c.path === '/properties/shortlist/sync')).toBe(true);
  });
  it('falls back to the browser list when the shortlist cannot load', async () => {
    window.localStorage.setItem('rentmatch-saved', '["a"]');
    const user = signIn();
    const { now } = await start({ 'GET /profile/': user, 'GET /properties/shortlist': reply({}, 500) });
    await waitFor(() => expect(now().property.saved).toEqual(['a']));
  });
  it('adds and removes on the server', async () => {
    const user = signIn();
    const { now } = await start({ 'GET /profile/': user, [`POST /properties/${PROPERTY}/shortlist`]: [PROPERTY], [`DELETE /properties/${PROPERTY}/shortlist`]: [] });
    await act(async () => now().property.toggleSave(PROPERTY));
    await waitFor(() => expect(now().property.toast?.message).toContain('saved'));
    await act(async () => now().property.toggleSave(PROPERTY));
    await waitFor(() => expect(now().property.saved).toEqual([]));
  });
  it.each([[reply({ detail: 'no' }, 500), 'no'], [() => { throw 'x'; }, 'Failed to update shortlist.']])('undoes a failed save', async (failure, message) => {
    const user = signIn();
    const { now } = await start({ 'GET /profile/': user, [`POST /properties/${PROPERTY}/shortlist`]: failure });
    await act(async () => now().property.toggleSave(PROPERTY));
    await waitFor(() => expect(now().property.toast?.message).toBe(message));
    expect(now().property.saved).toEqual([]);
  });

  it('asks a visitor to sign in before adding a property', async () => {
    const { now } = await start();
    act(() => now().property.openAddProperty());
    expect(now().auth).toMatchObject({ isAuthModalOpen: true, authModalRole: 'PROPERTY_LISTER' });
    act(() => now().property.openEditProperty({ listerId: 'x' } as any));
    act(() => now().property.openDeleteProperty({ listerId: 'x' } as any));
    await act(async () => now().property.togglePropertyStatus(PROPERTY));
    expect(now().property.toast?.type).toBe('error');
    await act(async () => now().property.confirmDelete());
    expect(now().property.isPropertyModalOpen).toBe(false);
  });
  it('does not let a tenant add a property', async () => {
    const user = signIn();
    const { now } = await start({ 'GET /profile/': user });
    act(() => now().property.openAddProperty());
    expect(now().property.toast?.message).toContain('403');
  });
  it('asks a lister without a phone for one', async () => {
    const user = signIn('landlord', null);
    const { now } = await start({ 'GET /profile/': user });
    expect(now().property.isPhonePromptOpen).toBe(true);
    act(() => now().property.closePhonePrompt());
    act(() => now().property.openAddProperty());
    expect(now().property.isPhonePromptOpen).toBe(true);
    act(() => now().property.closePhonePrompt());
    act(() => now().property.openPhonePrompt());
    expect(now().property.isPhonePromptOpen).toBe(true);
    act(() => now().auth.logout());
    await waitFor(() => expect(now().auth.isAuthenticated).toBe(false));
  });
  it('opens the add, edit and delete windows for the owner', async () => {
    const user = signIn('landlord');
    const { now } = await start({ 'GET /profile/': user, [`DELETE /properties/${MINE.id}`]: reply(null, 204), [`PUT /properties/${MINE.id}`]: apiProperty({ ...MINE, status: 'archived' }) });
    const own = now().property.properties.find((p) => p.id === MINE.id)!;
    act(() => now().property.openAddProperty());
    expect(now().property.isPropertyModalOpen).toBe(true);
    act(() => now().property.closePropertyModal());
    act(() => now().property.openEditProperty(own));
    expect(now().property.editingProperty?.id).toBe(own.id);
    await act(async () => now().property.handlePropertyFormSuccess(own, ''));
    expect(now().property.toast?.message).toBe('Property saved successfully!');
    await act(async () => now().property.togglePropertyStatus(own.id));
    expect(now().property.toast?.message).toContain('Inactive');
    await act(async () => now().property.togglePropertyStatus('missing'));
    expect(now().property.toast?.message).toContain('not found');
    act(() => now().property.openDeleteProperty(own));
    act(() => now().property.closeDeleteModal());
    act(() => now().property.openDeleteProperty(own));
    await act(async () => now().property.confirmDelete());
    expect(now().property.toast?.message).toContain('permanently deleted');
  });
  it.each([[reply({ detail: 'denied' }, 403), 'denied', 'denied'], [() => { throw 'x'; }, 'Failed to delete listing.', 'Failed to update property status.']])('shows delete and status errors', async (failure, deleteMessage, statusMessage) => {
    const user = signIn('landlord');
    const { now } = await start({ 'GET /profile/': user, [`DELETE /properties/${MINE.id}`]: failure, [`PUT /properties/${MINE.id}`]: failure });
    const own = now().property.properties.find((p) => p.id === MINE.id)!;
    act(() => now().property.openDeleteProperty(own));
    await act(async () => now().property.confirmDelete());
    expect(now().property.toast?.message).toBe(deleteMessage);
    await act(async () => now().property.togglePropertyStatus(own.id));
    expect(now().property.toast?.message).toBe(statusMessage);
  });
  it('opens WhatsApp with the stored phone', async () => {
    const open = vi.spyOn(window, 'open').mockReturnValue(null);
    const { now } = await start();
    await act(async () => now().property.openEnquiry(now().property.properties[0]));
    expect(open.mock.calls[0][0]).toContain('wa.me/919876500000');
    act(() => now().property.closeEnquiryModal());
  });
  it.each([
    [apiProperty(), 1], [apiProperty({ owner_phone: null }), 0], [reply({}, 500), 0],
  ])('looks up a missing phone before giving up', async (fresh, opened) => {
    const open = vi.spyOn(window, 'open').mockReturnValue(null);
    const { now } = await start({ [`GET /properties/${PROPERTY}`]: fresh });
    await act(async () => now().property.openEnquiry({ id: PROPERTY, listerPhone: '' } as any));
    expect(open).toHaveBeenCalledTimes(opened);
  });
});

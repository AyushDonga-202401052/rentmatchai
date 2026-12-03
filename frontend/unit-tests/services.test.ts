// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any */
import { describe, expect, it, vi } from 'vitest';
import { apiRequest, jsonBody } from '../src/services/apiClient';
import { AuthService, JWTService, ProfileService } from '../src/services/authService';
import { PropertyService, PropertyValidator } from '../src/services/propertyService';
import { AdminService } from '../src/services/adminService';
import { AISearchService } from '../src/services/aiSearchService';
import { apiProperty, apiUser, makeToken, mockApi, reply } from './helpers';

const sent = (call: { init: RequestInit }) => JSON.parse(call.init.body as string);

describe('apiRequest', () => {
  it('adds the bearer token and returns JSON', async () => {
    const calls = mockApi({ 'GET /x': { ok: 1 } });
    await expect(apiRequest('/x', { token: 'abc' })).resolves.toEqual({ ok: 1 });
    expect((calls[0].init.headers as Headers).get('Authorization')).toBe('Bearer abc');
  });
  it('returns undefined for 204', async () => {
    mockApi({ 'GET /x': reply(null, 204) });
    await expect(apiRequest('/x')).resolves.toBeUndefined();
  });
  it.each([
    [{ detail: 'bad detail' }, 'bad detail'],
    [{ message: 'bad message' }, 'bad message'],
    [{ detail: [{ msg: 'a' }, { msg: 'b' }] }, 'a, b'],
    [{ detail: [{}] }, 'Request failed (400)'],
    [{}, 'Request failed (400)'],
    [undefined, 'Request failed (400)'],
  ])('error body %j becomes "%s"', async (body, message) => {
    mockApi({ 'GET /x': reply(body, 400) });
    await expect(apiRequest('/x')).rejects.toThrow(message);
  });
  it('jsonBody sets the content type', () => {
    expect(jsonBody({ a: 1 })).toEqual({ headers: { 'Content-Type': 'application/json' }, body: '{"a":1}' });
  });
});

describe('JWTService.isTokenExpired', () => {
  it.each([
    ['a future expiry', makeToken(), false],
    ['a past expiry', makeToken(1), true],
    ['no payload', 'abc', true],
    ['a payload that is not JSON', 'a.!!!.c', true],
    ['a payload without exp', `a.${btoa('{}')}.c`, true],
  ])('with %s', (_name, token, expected) => {
    expect(JWTService.isTokenExpired(token)).toBe(expected);
  });
});

describe('AuthService', () => {
  const loginRoutes = (user = apiUser()) => ({ 'POST /login': { access_token: makeToken(), token_type: 'bearer' }, 'GET /profile/': user, 'POST /register': user, 'POST /google': { access_token: makeToken(), token_type: 'bearer' } });

  it.each([['tenant', 'TENANT'], ['landlord', 'PROPERTY_LISTER'], ['admin', 'ADMIN']])('maps role %s', async (role, mapped) => {
    mockApi(loginRoutes(apiUser({ role, phone: null })));
    const session = await AuthService.loginUser(' A@B.com ', 'p');
    expect(session.user.role).toBe(mapped);
    expect(AuthService.getSession()?.token).toBe(session.token);
  });
  it.each(['owner', null])('rejects role %s', async (role) => {
    mockApi(loginRoutes(apiUser({ role })));
    await expect(AuthService.loginUser('a@b.com', 'p')).rejects.toThrow('supported account role');
  });
  it('registers a lister and then logs in', async () => {
    const calls = mockApi(loginRoutes(apiUser({ role: 'landlord' })));
    await AuthService.registerUser({ firstName: ' A ', email: 'A@B.com', password: 'p', role: 'PROPERTY_LISTER', phone: ' ', otp: ' 1 ' });
    expect(sent(calls[0])).toMatchObject({ first_name: 'A', last_name: '', email: 'a@b.com', phone: null, role: 'landlord', otp: '1' });
  });
  it('registers a tenant by default', async () => {
    const calls = mockApi(loginRoutes());
    await AuthService.registerUser({ firstName: 'A', email: 'a@b.com', password: 'p', otp: '1' });
    expect(sent(calls[0]).role).toBe('tenant');
  });
  it('signs in with Google and needs a token', async () => {
    const calls = mockApi(loginRoutes());
    await expect(AuthService.loginWithGoogle('')).rejects.toThrow('no credentials');
    await AuthService.loginWithGoogle('g');
    await AuthService.loginWithGoogle('g', 'PROPERTY_LISTER', 'signup');
    expect(sent(calls[0])).toEqual({ token: 'g', role: 'tenant', mode: 'signin' });
    expect(sent(calls[2])).toEqual({ token: 'g', role: 'landlord', mode: 'signup' });
  });
  it('restores a valid session', async () => {
    mockApi({ 'GET /profile/': apiUser({ role: null }) });
    AuthService.setSession({ token: makeToken(), user: { role: 'TENANT', company: 'C', avatar: 'a' } as any });
    const session = await AuthService.restoreSession();
    expect(session?.user).toMatchObject({ role: 'TENANT', company: 'C', avatar: 'a' });
  });
  it.each([
    ['nothing stored', null],
    ['broken JSON', '{'],
    ['no user', '{"token":"t"}'],
    ['an expired token', JSON.stringify({ token: makeToken(1), user: {} })],
  ])('does not restore with %s', async (_name, raw) => {
    if (raw) window.localStorage.setItem('rentmatch_auth_session', raw);
    await expect(AuthService.restoreSession()).resolves.toBeNull();
  });
  it('clears the session when the profile call fails', async () => {
    mockApi({});
    AuthService.setSession({ token: makeToken(), user: {} as any });
    await expect(AuthService.restoreSession()).resolves.toBeNull();
    expect(AuthService.getSession()).toBeNull();
  });
  it('does nothing without a window', () => {
    vi.stubGlobal('window', undefined);
    expect(AuthService.getSession()).toBeNull();
    AuthService.setSession({} as any);
    AuthService.clearSession();
    vi.unstubAllGlobals();
  });
  it.each([
    ['/forgot-password', () => AuthService.sendPasswordResetOtp(' A@B.com ')],
    ['/verify-otp', () => AuthService.verifyPasswordResetOtp(' A@B.com ', ' 1 ')],
    ['/reset-password', () => AuthService.resetPasswordWithOtp(' A@B.com ', ' 1 ', 'n')],
    ['/send-email-otp', () => AuthService.sendEmailVerificationOtp(' A@B.com ', ' F ', ' L ', 'PROPERTY_LISTER')],
    ['/send-email-otp', () => AuthService.sendEmailVerificationOtp('a@b.com')],
    ['/verify-email-otp', () => AuthService.verifyEmailOtp(' A@B.com ', ' 1 ')],
  ])('posts to %s with a clean email', async (path, call) => {
    const calls = mockApi({ [`POST ${path}`]: { message: 'ok' } });
    await call();
    expect(sent(calls[0]).email).toBe('a@b.com');
  });
});

describe('ProfileService', () => {
  const user = { id: '1', role: 'TENANT', preferences: null } as any;
  it('saves profile, preferences and company, and refreshes the session', async () => {
    const token = makeToken();
    const calls = mockApi({ 'PUT /profile/': apiUser(), 'PUT /profile/preferences': {} });
    AuthService.setSession({ token, user });
    const out = await ProfileService.updateProfile(token, user, { firstName: 'A', company: 'Co', preferences: { budgetMax: 5, preferredBhk: '2', targetLocation: 'X' } });
    expect(out.company).toBe('Co');
    expect(sent(calls[1])).toEqual({ budget_max: 5, city: 'X' });
    expect(AuthService.getSession()?.user.company).toBe('Co');
  });
  it('updates without preferences or a stored session', async () => {
    const calls = mockApi({ 'PUT /profile/': apiUser() });
    await ProfileService.updateProfile('t', user, { lastName: 'B' });
    expect(calls).toHaveLength(1);
  });
  it('changes the password', async () => {
    mockApi({ 'POST /profile/change-password': { message: 'ok' } });
    await expect(ProfileService.changePassword('t', 'a', 'b')).resolves.toBe(true);
  });
});

describe('PropertyValidator', () => {
  const good = { title: 'Sunny Flat', description: 'A nice sunny flat', rent: 1, location: 'Koba', bedrooms: 1, propertyType: 'Apartment' };
  it('accepts a complete listing', () => {
    expect(PropertyValidator.validate({ ...good, pincode: '382007' })).toEqual({ isValid: true, errors: {} });
  });
  it.each([
    ['title', { title: 'abcd' }], ['title', { title: undefined }],
    ['description', { description: 'short' }], ['description', { description: undefined }],
    ['rent', { rent: 0 }], ['rent', { rent: 'abc' }],
    ['location', { location: 'ab' }], ['location', { location: undefined }],
    ['pincode', { pincode: '12' }], ['bedrooms', { bedrooms: 0 }], ['propertyType', { propertyType: '' }],
  ])('rejects a bad %s: %j', (field, change) => {
    expect(PropertyValidator.validate({ ...good, ...change }).errors).toHaveProperty(field);
  });
});

describe('PropertyService', () => {
  const mine = { id: '33333333-3333-3333-3333-333333333333', firstName: 'Me', lastName: 'User', email: 'me@x.com', phone: '' } as any;

  it('merges public and own listings and maps fields', async () => {
    mockApi({
      'GET /properties/': [apiProperty({ owner_name: null, owner_phone: null, image_url: 'data:image/webp;base64,AA', gallery_images: [{ image_url: 'g1' }, { id: 'i', image_url: 'g2', category: 'hall', display_order: 1 }] })],
      'GET /properties/mine': [apiProperty({ id: 'b', status: 'draft', security_deposit: null, area_sqft: null, furnishing_status: null, address_line: null, locality: null, postal_code: null, amenities: null, gallery_images: undefined, property_type: 'castle' })],
    });
    const [first, second] = await PropertyService.getAllProperties('t', mine);
    expect(first).toMatchObject({ listerName: 'Me', listerEmail: 'me@x.com', listerPhone: '', hasSavedThumbnail: true, gallery: ['g1', 'g2'], status: 'ACTIVE', propertyType: 'Apartment' });
    expect(second).toMatchObject({ status: 'INACTIVE', deposit: 0, sqft: 0, furnishing: 'Unfurnished', amenities: [], propertyType: 'castle', location: 'Gandhinagar', availableFrom: 'Available now' });
  });
  it('shows a general owner name to others', async () => {
    mockApi({ 'GET /properties/x': apiProperty({ owner_name: '', owner_phone: null }) });
    const property = await PropertyService.getProperty('x');
    expect(property).toMatchObject({ listerName: 'Property Owner', listerEmail: '', listerPhone: '' });
  });
  it('uses the full name and phone of the owner', async () => {
    mockApi({ 'GET /properties/x': apiProperty({ owner_name: null, owner_phone: null }) });
    const property = await PropertyService.getProperty('x', 't', { ...mine, lastName: 'Last', phone: '99' });
    expect(property).toMatchObject({ listerName: 'Me Last', listerPhone: '99' });
  });
  it('sends amenity filters and skips own listings', async () => {
    const calls = mockApi({ 'GET /properties/': [] });
    await PropertyService.getAllProperties('t', null, { amenities: [' Gym ', ''] });
    expect(calls).toHaveLength(1);
    expect(calls[0].path).toContain('amenities=Gym');
  });
  it.each([
    ['Studio', 'studio'], ['PG', 'pg'], ['Single room', 'room'], ['Villa', 'house'], ['House', 'house'],
    ['Independent Floor', 'house'], ['Penthouse', 'house'], ['Apartment', 'apartment'], ['Tent', 'other'], [undefined, 'apartment'],
  ])('sends property type %s as %s', async (propertyType, expected) => {
    const calls = mockApi({ 'PUT /properties/x': apiProperty() });
    await PropertyService.updateProperty('t', 'x', { propertyType: propertyType ?? '' });
    expect(sent(calls[0]).property_type).toBe(expected);
  });
  it.each([
    ['', null, 'India', 'India'], ['Pune', null, 'Pune', 'India'], ['Koba, Gandhinagar', 'Koba', 'Gandhinagar', 'India'],
    ['A, B, City, State', 'A, B', 'City', 'State'],
  ])('splits location "%s"', async (location, locality, city, state) => {
    const calls = mockApi({ 'PUT /properties/x': apiProperty() });
    await PropertyService.updateProperty('t', 'x', { location });
    expect(sent(calls[0])).toMatchObject({ locality, city, state });
  });
  it('creates a listing with every field', async () => {
    const calls = mockApi({ 'POST /properties/': apiProperty() });
    await PropertyService.createProperty('t', {
      title: 'Sunny Flat', description: 'A nice sunny flat', rent: '10', deposit: '5', location: 'Koba', bedrooms: 2, bathrooms: 2, sqft: 100,
      propertyType: 'Apartment', furnishing: 'Fully Furnished', availableFrom: '2026-05-01', addressLine: ' a ', pincode: ' 382007 ',
      status: 'ACTIVE', uploadedImageId: 'u', imageUrl: ' http://i ', uploadedPhotoIds: ['p'], retainedPhotoIds: ['r'], amenities: ['Gym'],
    });
    const body = sent(calls[0]);
    expect(body).toMatchObject({ furnishing_status: 'furnished', status: 'published', uploaded_image_id: 'u', image_url: 'http://i', available_from: '2026-05-01', amenities: ['Gym'] });
    expect(body).not.toHaveProperty('retained_photo_ids');
  });
  it('uses defaults for empty optional fields', async () => {
    const calls = mockApi({ 'POST /properties/': apiProperty() });
    await PropertyService.createProperty('t', { title: 'Sunny Flat', description: 'A nice sunny flat', rent: 1, location: 'Koba', bedrooms: 1, propertyType: 'PG', availableFrom: 'soon' });
    expect(sent(calls[0])).toMatchObject({ bathrooms: 1, security_deposit: null, area_sqft: null, available_from: null, amenities: [] });
  });
  it('sends retained photos and archive status on update', async () => {
    const calls = mockApi({ 'PUT /properties/x': apiProperty() });
    await PropertyService.updateProperty('t', 'x', { status: 'INACTIVE', retainedPhotoIds: [], amenities: undefined, imageUrl: ' ', description: ' ', bedrooms: 0 });
    expect(sent(calls[0])).toMatchObject({ status: 'archived', retained_photo_ids: [], description: 'No description provided.', bedrooms: 1 });
  });
  it('refuses to create an invalid listing', async () => {
    await expect(PropertyService.createProperty('t', {})).rejects.toMatchObject({ validationErrors: expect.any(Object) });
  });
  it.each([['ACTIVE', 'archived'], ['INACTIVE', 'published']])('toggles %s to %s', async (status, next) => {
    const calls = mockApi({ 'PUT /properties/x': apiProperty() });
    await PropertyService.togglePropertyStatus('t', { id: 'x', status } as any);
    expect(sent(calls[0]).status).toBe(next);
  });
  it.each([
    ['POST /properties/thumbnail/upload', () => PropertyService.uploadThumbnail('t', new File(['a'], 'a.png'))],
    ['POST /properties/thumbnail/upload', () => PropertyService.uploadThumbnail('t', new File(['a'], 'a.png'), 'p')],
    ['POST /properties/photos/upload', () => PropertyService.uploadPropertyPhoto('t', new File(['a'], 'a.png'), 'hall')],
    ['POST /properties/photos/upload', () => PropertyService.uploadPropertyPhoto('t', new File(['a'], 'a.png'), 'hall', 'p')],
    ['GET /properties/shortlist', () => PropertyService.getShortlist('t')],
    ['POST /properties/shortlist/sync', () => PropertyService.syncShortlist('t', ['a'])],
    ['POST /properties/p/shortlist', () => PropertyService.addToShortlist('t', 'p')],
    ['DELETE /properties/p/shortlist', () => PropertyService.removeFromShortlist('t', 'p')],
    ['GET /properties/p/visit-questions/saved', () => PropertyService.getSavedVisitQuestions('t', 'p')],
    ['POST /properties/p/visit-questions/saved', () => PropertyService.saveVisitQuestions('t', 'p', ['q'])],
    ['DELETE /properties/p/visit-questions/saved/q', () => PropertyService.deleteSavedVisitQuestion('t', 'p', 'q')],
    ['DELETE /properties/p', () => PropertyService.deleteProperty('t', 'p')],
    ['GET /admin/users', () => AdminService.listUsers('t', 0, 10)],
    ['GET /admin/properties', () => AdminService.listProperties('t', 10, 10)],
    ['POST /ai-search/query', () => AISearchService.query('t', 'q')],
    ['POST /ai-search/query', () => AISearchService.query('t', 'q', 's', 'p')],
    ['GET /ai-search/history', () => AISearchService.listHistory('t')],
    ['GET /ai-search/history', () => AISearchService.listHistory('t', ' a b ')],
    ['GET /ai-search/history/s', () => AISearchService.getSession('t', 's')],
    ['POST /ai-search/history', () => AISearchService.saveSession('t', 'a', 'b')],
    ['DELETE /ai-search/history/s', () => AISearchService.deleteSession('t', 's')],
    ['DELETE /ai-search/history', () => AISearchService.clearHistory('t')],
  ])('calls %s', async (route, call) => {
    const calls = mockApi({ [route]: {} });
    await call();
    expect(`${calls[0].method} ${calls[0].path.split('?')[0]}`).toBe(route);
  });
  it('returns generated questions', async () => {
    mockApi({ 'POST /properties/p/visit-questions/generate': { questions: ['q'] } });
    await expect(PropertyService.generateVisitQuestions('t', 'p')).resolves.toEqual(['q']);
  });
});

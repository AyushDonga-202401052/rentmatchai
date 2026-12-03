// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any */
import { vi } from 'vitest';

export function reply(body: unknown, status = 200) {
  return { ok: status < 400, status, json: async () => { if (body === undefined) throw new Error('not json'); return body; } } as Response;
}

type Handler = (url: string, init: RequestInit) => unknown;

/** Replace fetch. Routes are "METHOD /path"; the value is a body, a Response from reply(), or a function. */
export function mockApi(routes: Record<string, unknown | Handler>) {
  const calls: { method: string; path: string; init: RequestInit }[] = [];
  const fetcher = vi.fn(async (input: any, init: RequestInit = {}) => {
    const path = String(input).replace(/^.*\/api\/v1/, '').split('?')[0];
    const method = (init.method || 'GET').toUpperCase();
    calls.push({ method, path: String(input).replace(/^.*\/api\/v1/, ''), init });
    const key = `${method} ${path}`;
    if (!(key in routes)) return reply({ detail: `No stand-in for ${key}` }, 404);
    let value: any = routes[key];
    if (typeof value === 'function') value = await value(String(input), init);
    return value && typeof value.json === 'function' ? value : reply(value);
  });
  vi.stubGlobal('fetch', fetcher);
  return calls;
}

export const apiUser = (extra: object = {}) => ({
  id: '11111111-1111-1111-1111-111111111111', first_name: 'Asha', last_name: 'Rao', email: 'asha@example.com',
  phone: '9876543210', role: 'tenant', is_active: true, created_at: '2026-01-01T00:00:00Z', ...extra,
});

export const apiProperty = (extra: object = {}) => ({
  id: '22222222-2222-2222-2222-222222222222', owner_id: '33333333-3333-3333-3333-333333333333', owner_name: 'Owner One',
  owner_phone: '9876500000', title: 'Sunny Flat', description: 'A nice sunny flat', property_type: 'apartment',
  monthly_rent: '15000', security_deposit: '30000', bedrooms: 2, bathrooms: '1', area_sqft: '900',
  furnishing_status: 'furnished', address_line: '1 Road', locality: 'Kudasan', city: 'Gandhinagar', state: 'Gujarat',
  postal_code: '382007', available_from: null, status: 'published', image_url: null, gallery_images: [], amenities: ['Wi-Fi'],
  created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-02T00:00:00Z', ...extra,
});

export function makeToken(exp = Math.floor(Date.now() / 1000) + 3600) {
  return `x.${btoa(JSON.stringify({ exp })).replace(/=+$/, '')}.y`;
}

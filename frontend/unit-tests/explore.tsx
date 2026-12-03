// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any */
import React from 'react';
import { act, fireEvent, render } from '@testing-library/react';
import { ThemeProvider } from 'next-themes';
import { AuthProvider } from '../src/context/AuthContext';
import { PropertyProvider } from '../src/context/PropertyContext';
import { ToastProvider } from '../src/components/ui/notifications';
import { PageCurtains } from '../src/components/ui/page-curtains';
import { AuthService } from '../src/services/authService';
import { apiProperty, apiUser, makeToken, mockApi, reply } from './helpers';

export const OWNER = apiUser().id;
export const PID = apiProperty().id;

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider attribute="class">
      <ToastProvider><AuthProvider><PropertyProvider><PageCurtains>{children}</PageCurtains></PropertyProvider></AuthProvider></ToastProvider>
    </ThemeProvider>
  );
}

export type Who = 'visitor' | 'tenant' | 'landlord' | 'admin';

export const listings = () => [
  apiProperty({ owner_id: OWNER, gallery_images: [{ id: 'a', image_url: 'data:image/webp;base64,AA', category: 'hall' }, { id: 'b', image_url: 'http://x/b.png', category: 'kitchen' }], image_url: 'data:image/webp;base64,AA' }),
  apiProperty({ id: '55555555-5555-5555-5555-555555555555', title: 'Old House', property_type: 'house', status: 'draft', owner_id: OWNER, bedrooms: 3, monthly_rent: '45000', amenities: ['Gym', 'Parking'] }),
  apiProperty({ id: '66666666-6666-6666-6666-666666666666', title: 'Student PG', property_type: 'pg', locality: 'Raysan', owner_phone: null, bedrooms: 1, monthly_rent: '7000', amenities: [] }),
];

const card = { id: PID, title: 'Sunny Flat', price: '₹15,000', monthly_rent: 15000, location: 'Kudasan', city: 'Gandhinagar', beds: '2 BHK', bedrooms: 2, property_type: 'apartment', matchScore: 90, semanticScore: 80, badge: 'TOP MATCH', match_reasons: ['2 BHK match'], furnishing_status: 'furnished' };
const history = (category: string, id: string) => ({ id, title: `Search ${category}`, preview_prompt: '2 bhk', category, timestamp: 'now', created_at: '2026-01-01', updated_at: '2026-01-01' });
const messages = [
  { id: 'm1', role: 'user', content: '2 bhk', timestamp: '1:00 PM' },
  { id: 'm2', role: 'assistant', content: '**Found** homes\n- one\n- two', timestamp: '1:00 PM', parsed_filters: { intent: 'search', localities: ['Kudasan'], bedrooms: 2, budget_max: 20000, furnishing_status: 'furnished', keywords: ['gym'] }, properties: [card, { ...card, id: 'q', badge: null, matchScore: 60 }] },
  { id: 'm3', role: 'assistant', content: 'questions', timestamp: '1:01 PM', visit_questions: { property_id: PID, property_title: 'Sunny Flat', shortlisted: true, questions: ['Water?', 'Power?'], candidates: [] } },
  { id: 'm4', role: 'assistant', content: 'choose', timestamp: '1:02 PM', visit_questions: { shortlisted: false, questions: [], candidates: [{ id: PID, title: 'Sunny Flat', location: 'Kudasan', price: '₹1' }] } },
];

export function routes(who: Who = 'visitor', extra: Record<string, unknown> = {}) {
  const user = apiUser({ role: who === 'visitor' ? 'tenant' : who });
  const session = { ...history('Today', 's1'), messages };
  const saved = [{ id: 'v1', property_id: PID, question_text: 'Water?', created_at: '2026-01-01' }];
  const table: Record<string, unknown> = {
    'GET /properties/': listings(), 'GET /properties/mine': listings(), 'GET /properties/shortlist': listings().map((p) => p.id),
    'POST /properties/shortlist/sync': listings().map((p) => p.id), 'GET /profile/': user, 'PUT /profile/': user,
    'GET /profile/preferences': {}, 'PUT /profile/preferences': {}, 'POST /profile/change-password': { message: 'ok' },
    'POST /login': { access_token: makeToken() }, 'POST /register': user, 'POST /google': { access_token: makeToken() },
    'POST /send-email-otp': { message: 'ok' }, 'POST /verify-email-otp': { valid: true }, 'POST /forgot-password': { message: 'ok' },
    'POST /verify-otp': { valid: true }, 'POST /reset-password': { message: 'ok' },
    'GET /ai-search/history': ['Today', 'Yesterday', 'Previous 7 Days', 'Older'].map((c, i) => history(c, `s${i + 1}`)),
    'GET /ai-search/history/s1': session, 'DELETE /ai-search/history/s1': reply(null, 204), 'DELETE /ai-search/history': reply(null, 204),
    'POST /ai-search/history': history('Today', 's9'),
    'POST /ai-search/query': { session: history('Today', 's1'), user_message: messages[0], assistant_message: messages[1] },
    'POST /properties/': listings()[0],
    'GET /admin/users': { items: [{ id: 'u', first_name: 'A', last_name: null, email: 'a@b.com', role: null, is_active: true, created_at: '2026-01-01' }, { id: 'u2', first_name: 'B', last_name: 'C', email: 'c@b.com', role: 'landlord', is_active: false, created_at: '2026-02-01' }], total: 25, skip: 0, limit: 10 },
    'GET /admin/properties': { items: [{ id: 'p', title: 'T', property_type: 'pg', locality: null, city: 'C', state: 'S', monthly_rent: '5', owner_name: 'O', status: 'published', created_at: '2026-01-01' }], total: 1, skip: 0, limit: 10 },
    'POST /properties/thumbnail/upload': { id: 't1', image_url: 'data:image/webp;base64,AA' },
    'POST /properties/photos/upload': { id: 't2', image_url: 'data:image/webp;base64,BB' },
  };
  for (const p of listings()) {
    table[`GET /properties/${p.id}`] = p;
    table[`PUT /properties/${p.id}`] = p;
    table[`DELETE /properties/${p.id}`] = reply(null, 204);
    table[`POST /properties/${p.id}/shortlist`] = [p.id];
    table[`DELETE /properties/${p.id}/shortlist`] = [];
    table[`POST /properties/${p.id}/visit-questions/generate`] = { questions: ['Water?', 'Power?'] };
    table[`GET /properties/${p.id}/visit-questions/saved`] = saved;
    table[`POST /properties/${p.id}/visit-questions/saved`] = saved;
    table[`DELETE /properties/${p.id}/visit-questions/saved/v1`] = reply(null, 204);
  }
  return { ...table, ...extra };
}

/** Same routes, but every call except sign-in and loading fails. */
export function failingRoutes(who: Who) {
  const table = routes(who);
  for (const key of Object.keys(table)) if (key !== 'GET /profile/') table[key] = reply({ detail: 'Server said no' }, 500);
  return table;
}

export function signInAs(who: Who) {
  if (who !== 'visitor') AuthService.setSession({ token: makeToken(), user: { role: who === 'landlord' ? 'PROPERTY_LISTER' : who === 'admin' ? 'ADMIN' : 'TENANT' } as any });
}

export const settle = async (ms = 0) => { await act(async () => { await new Promise((r) => setTimeout(r, ms)); }); };

export async function mount(ui: React.ReactElement, who: Who = 'visitor', table = routes(who)) {
  signInAs(who);
  const calls = mockApi(table);
  window.open = (() => null) as any;
  window.confirm = () => true;
  window.alert = () => {};
  URL.createObjectURL = () => 'blob:x';
  URL.revokeObjectURL = () => {};
  const view = render(<Providers>{ui}</Providers>);
  await settle(5);
  return { ...view, calls };
}

function valueFor(el: HTMLInputElement | HTMLTextAreaElement): string {
  const hint = `${el.type} ${el.name} ${el.id} ${el.placeholder} ${el.getAttribute('aria-label')}`.toLowerCase();
  if (hint.includes('email') || hint.includes('@')) return 'asha@example.com';
  if (hint.includes('password') || hint.includes('••')) return 'Passw0rd123';
  if (el.type === 'date') return '2026-05-01';
  if (el.type === 'number' || /rent|deposit|budget|sqft|bed|bath/.test(hint)) return '2';
  if (/phone|whatsapp|98/.test(hint)) return '9876543210';
  if (/pin|382/.test(hint)) return '382007';
  if (/code|otp|digit/.test(hint)) return '1';
  if (el.type === 'url' || hint.includes('http')) return 'http://example.com/a.png';
  if (el.type === 'range') return '20000';
  return 'Kudasan sunny two bedroom flat';
}

/**
 * Use a screen like a person would: type in every field and click every control, several times over,
 * so that event handlers run. It checks that nothing crashes; behaviour is asserted in other tests.
 */
export async function explore(rounds = 3, skip: RegExp = /^$/) {
  const clicked = new WeakSet<Element>();
  for (let round = 0; round < rounds; round++) {
    for (const el of Array.from(document.body.querySelectorAll<HTMLInputElement>('input, textarea'))) {
      if (!el.isConnected || el.disabled) continue;
      await act(async () => {
        if (el.type === 'file') fireEvent.change(el, { target: { files: [new File(['a'], 'a.png', { type: 'image/png' })] } });
        else if (el.type === 'checkbox' || el.type === 'radio') fireEvent.click(el);
        else {
          fireEvent.focus(el);
          fireEvent.change(el, { target: { value: valueFor(el) } });
          fireEvent.keyDown(el, { key: 'Enter' });
          fireEvent.keyDown(el, { key: 'Backspace' });
          fireEvent.paste(el, { clipboardData: { getData: () => '123456' } });
          fireEvent.blur(el);
        }
      });
    }
    for (const el of Array.from(document.body.querySelectorAll<HTMLSelectElement>('select'))) {
      if (el.options.length) await act(async () => { fireEvent.change(el, { target: { value: el.options[el.options.length - 1].value } }); });
    }
    const targets = Array.from(document.body.querySelectorAll<HTMLElement>('button, a, [role="button"], [role="tab"], [role="menuitem"], [role="option"], [role="switch"], label, img, article, tr, .cursor-pointer'));
    for (const el of targets) {
      if (!el.isConnected || clicked.has(el) || skip.test(el.textContent || '')) continue;
      clicked.add(el);
      await act(async () => {
        fireEvent.mouseEnter(el);
        fireEvent.mouseMove(el, { clientX: 5, clientY: 5 });
        fireEvent.click(el);
        fireEvent.mouseLeave(el);
      });
    }
    for (const form of Array.from(document.body.querySelectorAll('form'))) await act(async () => { fireEvent.submit(form); });
    await act(async () => {
      for (const key of ['ArrowRight', 'ArrowLeft', 'ArrowDown', 'Escape']) fireEvent.keyDown(window, { key });
      fireEvent.mouseDown(document.body);
      fireEvent.scroll(window, { target: { scrollY: 400 } });
      fireEvent.resize(window);
    });
    await settle(5);
  }
}

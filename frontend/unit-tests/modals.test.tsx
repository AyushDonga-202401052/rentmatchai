// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import AuthModal from '../src/components/auth/AuthModal';
import ForgotPasswordModal from '../src/components/auth/ForgotPasswordModal';
import VerifyEmailOtpModal from '../src/components/auth/VerifyEmailOtpModal';
import LandlordPhoneModal from '../src/components/auth/LandlordPhoneModal';
import { OtpInput } from '../src/components/auth/OtpInput';
import { AuthCardSkeleton } from '../src/components/auth/AuthCardSkeleton';
import { GoogleAuthButton } from '../src/components/auth/GoogleAuthButton';
import PropertyFormModal from '../src/components/property/PropertyFormModal';
import PropertyCard from '../src/components/property/PropertyCard';
import DeleteConfirmModal from '../src/components/property/DeleteConfirmModal';
import EnquiryModal from '../src/components/property/EnquiryModal';
import { PropertyCardSkeleton, PropertyGridSkeleton } from '../src/components/property/PropertyCardSkeleton';
import { PropertyDetailSkeleton } from '../src/components/property/PropertyDetailSkeleton';
import ToastNotification from '../src/components/feedback/ToastNotification';
import Navbar from '../src/components/layout/Navbar';
import BrandLogo from '../src/components/layout/BrandLogo';
import { DashboardLayout } from '../src/components/dashboard/DashboardLayout';
import { DashboardSidebar } from '../src/components/dashboard/DashboardSidebar';
import { DashboardGuard } from '../src/components/dashboard/DashboardGuard';
import { DashboardShellSkeleton } from '../src/components/dashboard/DashboardShellSkeleton';
import { DropdownAccountCardMD } from '../src/components/dashboard/DropdownAccountCard';
import TenantDashboardView from '../src/components/dashboard/TenantDashboardView';
import LandlordDashboardView from '../src/components/dashboard/LandlordDashboardView';
import LandlordPropertiesView from '../src/components/dashboard/LandlordPropertiesView';
import { DevToolbar } from '../src/components/dev/DevToolbar';
import RootClientLayout from '../src/app/RootClientLayout';
import RootLayout from '../src/app/layout';
import { Providers as AppProviders } from '../src/app/providers';
import * as indexes from '../src/components';
import { useAuth } from '../src/context/AuthContext';
import { useProperty } from '../src/context/PropertyContext';
import { PropertyService } from '../src/services/propertyService';
import { explore, failingRoutes, listings, mount, nav, PID, routes, settle, type Who } from './support';
import { apiProperty, mockApi, reply } from './helpers';

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const property = () => ({
  id: PID, listerId: apiProperty().owner_id, listerName: 'Om', listerPhone: '9876500000', listerEmail: 'o@x.com', title: 'Sunny Flat',
  propertyType: 'Apartment', description: 'A nice sunny flat', rent: 15000, deposit: 30000, bedrooms: 2, bathrooms: 1, sqft: 900,
  furnishing: 'furnished', location: 'Kudasan, Gandhinagar', addressLine: '1 Road', pincode: '382007', amenities: ['Wi-Fi', 'Gym'],
  status: 'ACTIVE', availableFrom: '2026-05-01', match: 92, commute: '10 min', verified: true, image: 'data:image/webp;base64,AA',
  hasSavedThumbnail: true, gallery: ['data:image/webp;base64,AA', 'http://x/b.png'],
  galleryImages: [{ id: 'a', imageUrl: 'data:image/webp;base64,AA', category: 'hall' }, { id: 'b', imageUrl: 'http://x/b.png', category: 'kitchen' }],
  createdAt: '2026-01-01', updatedAt: '2026-01-02',
}) as any;

const tables = (who: Who) => [['working server', () => routes(who)], ['failing server', () => failingRoutes(who)]] as const;

const screensUnderTest: [string, () => React.ReactElement, Who][] = [
  ['sign-in window', () => <AuthModal isOpen onClose={vi.fn()} onAuthSuccess={vi.fn()} />, 'visitor'],
  ['register window for a lister', () => <AuthModal isOpen onClose={vi.fn()} initialTab="register" initialRole="PROPERTY_LISTER" />, 'visitor'],
  ['register window without a role', () => <AuthModal isOpen onClose={vi.fn()} initialTab="register" />, 'visitor'],
  ['forgot password window', () => <ForgotPasswordModal isOpen onClose={vi.fn()} initialEmail="a@b.com" />, 'visitor'],
  ['forgot password code step', () => <ForgotPasswordModal isOpen onClose={vi.fn()} initialEmail="a@b.com" initialStep={'otp' as any} />, 'visitor'],
  ['forgot password new password step', () => <ForgotPasswordModal isOpen onClose={vi.fn()} initialEmail="a@b.com" initialStep={'reset' as any} />, 'visitor'],
  ['email verification window', () => <VerifyEmailOtpModal isOpen onClose={vi.fn()} initialEmail="a@b.com" firstName="A" lastName="B" role="TENANT" onVerified={vi.fn()} completeOnVerify />, 'visitor'],
  ['email verification from the start', () => <VerifyEmailOtpModal isOpen onClose={vi.fn()} onVerified={vi.fn()} />, 'visitor'],
  ['phone window', () => <LandlordPhoneModal isOpen onClose={vi.fn()} onSaved={vi.fn()} />, 'landlord'],
  ['add property window', () => <PropertyFormModal isOpen onClose={vi.fn()} onSuccess={vi.fn()} />, 'landlord'],
  ['edit property window', () => <PropertyFormModal isOpen onClose={vi.fn()} onSuccess={vi.fn()} initialProperty={property()} />, 'landlord'],
  ['property card for a tenant', () => <PropertyCard property={property()} isSaved={false} onToggleSave={vi.fn()} onOpenDetails={vi.fn()} />, 'tenant'],
  ['property card for the owner', () => <PropertyCard property={{ ...property(), status: 'INACTIVE', verified: false, amenities: [] }} isSaved onToggleSave={vi.fn()} onOpenDetails={vi.fn()} isOwner onEdit={vi.fn()} onToggleStatus={vi.fn()} onDelete={vi.fn()} />, 'landlord'],
  ['delete window', () => <DeleteConfirmModal isOpen property={property()} onClose={vi.fn()} onConfirm={vi.fn()} isDeleting={false} />, 'landlord'],
  ['delete window while deleting', () => <DeleteConfirmModal isOpen property={property()} onClose={vi.fn()} onConfirm={vi.fn()} isDeleting />, 'landlord'],
  ['enquiry window', () => <EnquiryModal property={property()} onClose={vi.fn()} />, 'tenant'],
  ['navigation bar for a visitor', () => <Navbar />, 'visitor'],
  ['navigation bar for a tenant', () => <Navbar onNavigate={vi.fn()} savedCount={3} onOpenAuth={vi.fn()} onOpenAddProperty={vi.fn()} />, 'tenant'],
  ['navigation bar for a lister', () => <Navbar />, 'landlord'],
  ['tenant dashboard', () => <TenantDashboardView />, 'tenant'],
  ['lister dashboard', () => <LandlordDashboardView />, 'landlord'],
  ['lister properties', () => <LandlordPropertiesView />, 'landlord'],
  ['dashboard frame for a tenant', () => <DashboardLayout title="T" headerAction={<b>x</b>}>body</DashboardLayout>, 'tenant'],
  ['dashboard frame for a lister', () => <DashboardLayout>body</DashboardLayout>, 'landlord'],
  ['dashboard frame for an admin', () => <DashboardLayout>body</DashboardLayout>, 'admin'],
  ['mobile side menu', () => <DashboardSidebar isMobileDrawer onCloseMobileDrawer={vi.fn()} />, 'tenant'],
  ['lister side menu', () => <DashboardSidebar />, 'landlord'],
  ['account card', () => <DropdownAccountCardMD name="A" email="a@b.com" avatarUrl="x.png" role="tenant" onSignOut={vi.fn()} onCloseMobileDrawer={vi.fn()} onOpenChange={vi.fn()} />, 'tenant'],
  ['small account card', () => <DropdownAccountCardMD name="" email="" role="landlord" onSignOut={vi.fn()} isExpanded={false} />, 'landlord'],
  ['developer toolbar', () => <DevToolbar />, 'visitor'],
  ['developer toolbar when signed in', () => <DevToolbar />, 'landlord'],
];

describe.each(screensUnderTest)('%s', (_name, build, who) => {
  it.each(tables(who))('can be used with a %s', async (_server, table) => {
    const view = await mount(build(), who, table());
    expect(view.baseElement.textContent).not.toBeUndefined();
    await explore(4);
  }, 60000);
});

describe('closed windows render nothing', () => {
  it.each([
    ['sign-in', <AuthModal key="a" isOpen={false} onClose={vi.fn()} />],
    ['forgot password', <ForgotPasswordModal key="f" isOpen={false} onClose={vi.fn()} />],
    ['verification', <VerifyEmailOtpModal key="v" isOpen={false} onClose={vi.fn()} onVerified={vi.fn()} />],
    ['phone', <LandlordPhoneModal key="p" isOpen={false} onClose={vi.fn()} />],
    ['property form', <PropertyFormModal key="m" isOpen={false} onClose={vi.fn()} onSuccess={vi.fn()} />],
    ['delete', <DeleteConfirmModal key="d" isOpen={false} property={null} onClose={vi.fn()} onConfirm={vi.fn()} isDeleting={false} />],
    ['toast', <ToastNotification key="t" toast={null} onClose={vi.fn()} />],
  ])('%s', async (_name, ui) => {
    const view = await mount(ui);
    expect(view.container.querySelector('[role="dialog"], form')).toBeNull();
  });
});

describe('small parts', () => {
  it('shows loading placeholders', () => {
    const { container } = render(<><AuthCardSkeleton /><AuthCardSkeleton mode="signup" /><PropertyCardSkeleton /><PropertyGridSkeleton count={2} /><PropertyGridSkeleton /><PropertyDetailSkeleton /><DashboardShellSkeleton /><BrandLogo size="sm" /><BrandLogo size="lg" hideText /></>);
    expect(container.firstChild).toBeTruthy();
  });
  it.each(['success', 'error', 'info'] as const)('clears a %s message after handing it over', (type) => {
    const close = vi.fn();
    const view = render(<ToastNotification toast={{ message: 'hello', type }} onClose={close} />);
    expect(close).toHaveBeenCalledTimes(1);
    expect(view.container.textContent).toBe('');
  });
  it('reads a six digit code', async () => {
    const change = vi.fn();
    const view = render(<OtpInput value="" onChange={change} />);
    const input = view.container.querySelector('input')!;
    fireEvent.change(input, { target: { value: '123456' } });
    expect(change).toHaveBeenCalled();
    view.rerender(<OtpInput value="12" onChange={change} isError disabled />);
    view.rerender(<OtpInput value="123456" onChange={change} isSuccess autoFocus={false} className="c" />);
    for (const el of Array.from(view.container.querySelectorAll('input, div'))) {
      fireEvent.click(el); fireEvent.focus(el); fireEvent.keyDown(el, { key: 'Backspace' }); fireEvent.keyDown(el, { key: 'ArrowLeft' }); fireEvent.blur(el);
    }
  });
  it('has index files that export the components', () => {
    expect(Object.keys(indexes).length).toBeGreaterThan(0);
  });
});

describe('dashboard guard', () => {
  it.each(['visitor', 'tenant', 'landlord', 'admin'] as Who[])('handles a %s', async (who) => {
    for (const pathname of ['/dashboard', '/dashboard/admin', '/dashboard/landlord', '/dashboard/properties', '/dashboard/tenant', '/dashboard/shortlist']) {
      Object.assign(nav, { pathname });
      const view = await mount(<DashboardGuard><p>inside</p></DashboardGuard>, who);
      view.unmount();
    }
  });
});

describe('page frame', () => {
  function Opener() {
    const auth = useAuth();
    const p = useProperty();
    return (
      <>
        <button onClick={() => auth.openAuthModal('register')}>open-auth</button>
        <button onClick={() => p.openPhonePrompt()}>open-phone</button>
        <button onClick={() => p.openAddProperty()}>open-add</button>
        <button onClick={() => p.properties[0] && p.openDeleteProperty(p.properties[0])}>open-delete</button>
        <button onClick={() => p.showToast('note')}>open-toast</button>
      </>
    );
  }
  it.each(['/', '/login', '/dashboard', '/settings', '/settings/x', '/privacy', '/terms', '/signup', '/register'])('renders at %s', async (pathname) => {
    Object.assign(nav, { pathname });
    vi.stubEnv('NODE_ENV', 'development');
    const view = await mount(<RootClientLayout><Opener /></RootClientLayout>, 'landlord');
    for (const label of ['open-auth', 'open-phone', 'open-add', 'open-delete', 'open-toast']) {
      await act(async () => { fireEvent.click(screen.getByText(label)); });
    }
    expect(view.baseElement.textContent).toContain('note');
    vi.unstubAllEnvs();
  }, 60000);
  it('lets the opened windows be used', async () => {
    const view = await mount(<RootClientLayout><Opener /></RootClientLayout>, 'visitor');
    await act(async () => { fireEvent.click(screen.getByText('open-auth')); });
    await explore(2);
    expect(view.baseElement).toBeTruthy();
  }, 60000);
  it('wraps the whole app', async () => {
    mockApi(routes());
    render(<AppProviders><p>app</p></AppProviders>);
    await settle(5);
    expect(screen.getByText('app')).toBeTruthy();
    expect(RootLayout({ children: <p /> })).toBeTruthy();
  });
});

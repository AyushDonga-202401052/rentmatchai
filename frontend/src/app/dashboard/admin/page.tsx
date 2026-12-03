'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Building2,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Users,
} from 'lucide-react';
import { useAuth } from '@/src/context/AuthContext';
import { useProperty } from '@/src/context/PropertyContext';
import { usePageCurtains } from '@/src/components/ui/page-curtains';
import { DashboardShellSkeleton } from '@/src/components/dashboard/DashboardShellSkeleton';
import { DeleteConfirmModal } from '@/src/components/property';
import { Button } from '@/src/components/ui/button';
import {
  AdminService,
  type AdminPage,
  type AdminPropertyRecord,
  type AdminUserRecord,
} from '@/src/services/adminService';

const PAGE_SIZE = 20;
type AdminSection = 'users' | 'properties';
type AdminDeleteTarget =
  | { kind: 'user'; item: AdminUserRecord }
  | { kind: 'property'; item: AdminPropertyRecord }
  | null;

function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value));
}

function formatRent(value: number | string): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(Number(value));
}

function displayLabel(value: string | null | undefined): string {
  if (!value) return '—';
  return value.charAt(0).toUpperCase() + value.slice(1).replaceAll('_', ' ');
}

function pageCount<T>(page: AdminPage<T> | null): number {
  return Math.max(1, Math.ceil((page?.total || 0) / PAGE_SIZE));
}

function Pagination({
  currentPage,
  totalPages,
  onChange,
}: {
  currentPage: number;
  totalPages: number;
  onChange: (page: number) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-t border-zinc-200 px-4 py-3 dark:border-zinc-800">
      <p className="text-xs text-zinc-500 dark:text-zinc-400">
        Page {currentPage + 1} of {totalPages}
      </p>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => onChange(currentPage - 1)}
          disabled={currentPage === 0}
          className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-3 py-2 text-xs font-medium text-zinc-700 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
        >
          <ChevronLeft size={14} aria-hidden="true" />
          Previous
        </button>
        <button
          type="button"
          onClick={() => onChange(currentPage + 1)}
          disabled={currentPage + 1 >= totalPages}
          className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-3 py-2 text-xs font-medium text-zinc-700 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
        >
          Next
          <ChevronRight size={14} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

function StateMessage({
  loading,
  error,
  empty,
  onRetry,
}: {
  loading: boolean;
  error: string | null;
  empty: boolean;
  onRetry: () => void;
}) {
  if (loading) {
    return (
      <div role="status" className="px-4 py-12 text-center text-sm text-zinc-500 dark:text-zinc-400">
        Loading records…
      </div>
    );
  }
  if (error) {
    return (
      <div role="alert" className="px-4 py-10 text-center">
        <p className="text-sm font-medium text-red-700 dark:text-red-300">{error}</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 inline-flex items-center gap-2 rounded-lg border border-zinc-200 px-3 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
        >
          <RefreshCw size={14} aria-hidden="true" />
          Try again
        </button>
      </div>
    );
  }
  if (empty) {
    return (
      <div className="px-4 py-12 text-center text-sm text-zinc-500 dark:text-zinc-400">
        No records found.
      </div>
    );
  }
  return null;
}

export default function AdminPage() {
  const router = useRouter();
  const { user: currentUser, isAuthenticated, isAdmin, loading: authLoading, token } = useAuth();
  const { showToast, refreshProperties } = useProperty();
  const { navigateWithCurtains } = usePageCurtains();
  const [section, setSection] = useState<AdminSection>('users');
  const [users, setUsers] = useState<AdminPage<AdminUserRecord> | null>(null);
  const [properties, setProperties] = useState<AdminPage<AdminPropertyRecord> | null>(null);
  const [userPage, setUserPage] = useState(0);
  const [propertyPage, setPropertyPage] = useState(0);
  const [usersLoading, setUsersLoading] = useState(true);
  const [propertiesLoading, setPropertiesLoading] = useState(true);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [propertiesError, setPropertiesError] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const [deleteTarget, setDeleteTarget] = useState<AdminDeleteTarget>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.replace('/login?redirect=%2Fdashboard%2Fadmin');
    } else if (!isAdmin) {
      router.replace('/dashboard');
    }
  }, [authLoading, isAuthenticated, isAdmin, router]);

  useEffect(() => {
    if (authLoading || !isAdmin || !token) return;
    let active = true;
    setUsersLoading(true);
    setPropertiesLoading(true);
    setUsersError(null);
    setPropertiesError(null);

    AdminService.listUsers(token, userPage * PAGE_SIZE, PAGE_SIZE)
      .then((result) => {
        if (active) setUsers(result);
      })
      .catch((error: unknown) => {
        if (active) setUsersError(error instanceof Error ? error.message : 'Unable to load users.');
      })
      .finally(() => {
        if (active) setUsersLoading(false);
      });

    AdminService.listProperties(token, propertyPage * PAGE_SIZE, PAGE_SIZE)
      .then((result) => {
        if (active) setProperties(result);
      })
      .catch((error: unknown) => {
        if (active) setPropertiesError(error instanceof Error ? error.message : 'Unable to load properties.');
      })
      .finally(() => {
        if (active) setPropertiesLoading(false);
      });

    return () => {
      active = false;
    };
  }, [authLoading, isAdmin, token, userPage, propertyPage, retryKey]);

  if (authLoading || !isAuthenticated || !isAdmin) return <DashboardShellSkeleton />;

  const usersTotalPages = pageCount(users);
  const propertiesTotalPages = pageCount(properties);

  const handleConfirmDelete = async () => {
    if (!deleteTarget || !token) return;
    setIsDeleting(true);
    try {
      if (deleteTarget.kind === 'user') {
        await AdminService.deleteUser(token, deleteTarget.item.id);
        showToast(`Deleted user ${deleteTarget.item.email}.`, 'success');
        if (users && users.items.length === 1 && userPage > 0) {
          setUserPage((page) => Math.max(0, page - 1));
        }
      } else {
        await AdminService.deleteProperty(token, deleteTarget.item.id);
        showToast(`Deleted property "${deleteTarget.item.title}".`, 'success');
        if (properties && properties.items.length === 1 && propertyPage > 0) {
          setPropertyPage((page) => Math.max(0, page - 1));
        }
      }
      setDeleteTarget(null);
      setRetryKey((value) => value + 1);
      await refreshProperties();
    } catch (error: unknown) {
      showToast(error instanceof Error ? error.message : 'Failed to delete record.', 'error');
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <section className="mx-auto w-full max-w-7xl space-y-6">
      <header className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-zinc-950 dark:text-white">Admin overview</h2>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            Manage registered accounts and property listings.
          </p>
        </div>
      </header>

      <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
        <div role="tablist" aria-label="Admin data" className="flex gap-1 border-b border-zinc-200 px-3 pt-3 dark:border-zinc-800 sm:px-5">
          <button
            type="button"
            role="tab"
            aria-selected={section === 'users'}
            onClick={() => setSection('users')}
            className={`inline-flex items-center gap-2 rounded-t-lg border-b-2 px-3 py-3 text-sm font-semibold ${
              section === 'users'
                ? 'border-zinc-900 text-zinc-950 dark:border-white dark:text-white'
                : 'border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200'
            }`}
          >
            <Users size={16} aria-hidden="true" />
            Users
            <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs dark:bg-zinc-800">
              {users?.total ?? '—'}
            </span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={section === 'properties'}
            onClick={() => setSection('properties')}
            className={`inline-flex items-center gap-2 rounded-t-lg border-b-2 px-3 py-3 text-sm font-semibold ${
              section === 'properties'
                ? 'border-zinc-900 text-zinc-950 dark:border-white dark:text-white'
                : 'border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200'
            }`}
          >
            <Building2 size={16} aria-hidden="true" />
            Properties
            <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs dark:bg-zinc-800">
              {properties?.total ?? '—'}
            </span>
          </button>
        </div>

        {section === 'users' ? (
          <div role="tabpanel">
            {usersLoading || usersError || !users?.items.length ? (
              <StateMessage
                loading={usersLoading}
                error={usersError}
                empty={!users?.items.length}
                onRetry={() => setRetryKey((value) => value + 1)}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-sm">
                  <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:bg-zinc-950/50 dark:text-zinc-400">
                    <tr>
                      <th scope="col" className="px-5 py-3">Name</th>
                      <th scope="col" className="px-5 py-3">Email</th>
                      <th scope="col" className="px-5 py-3">Role</th>
                      <th scope="col" className="px-5 py-3">Status</th>
                      <th scope="col" className="px-5 py-3">Registered</th>
                      <th scope="col" className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                    {users.items.map((user) => {
                      const isSelf = currentUser?.id === user.id;
                      return (
                        <tr key={user.id} className="text-zinc-700 dark:text-zinc-200">
                          <td className="px-5 py-4 font-medium text-zinc-950 dark:text-white">
                            {[user.first_name, user.last_name].filter(Boolean).join(' ')}
                          </td>
                          <td className="px-5 py-4">{user.email}</td>
                          <td className="px-5 py-4">{displayLabel(user.role)}</td>
                          <td className="px-5 py-4">{user.is_active ? 'Active' : 'Inactive'}</td>
                          <td className="px-5 py-4">{formatDate(user.created_at)}</td>
                          <td className="px-5 py-4 text-right">
                            <Button
                              type="button"
                              variant="destructive"
                              size="xs"
                              disabled={isSelf}
                              title={isSelf ? 'You cannot delete your own admin account' : `Delete ${user.email}`}
                              onClick={() => setDeleteTarget({ kind: 'user', item: user })}
                              className="cursor-pointer"
                            >
                              <Trash2 size={12} aria-hidden="true" />
                              <span>{isSelf ? 'Current' : 'Delete'}</span>
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <Pagination
                  currentPage={userPage}
                  totalPages={usersTotalPages}
                  onChange={setUserPage}
                />
              </div>
            )}
          </div>
        ) : (
          <div role="tabpanel">
            {propertiesLoading || propertiesError || !properties?.items.length ? (
              <StateMessage
                loading={propertiesLoading}
                error={propertiesError}
                empty={!properties?.items.length}
                onRetry={() => setRetryKey((value) => value + 1)}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[860px] text-left text-sm">
                  <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:bg-zinc-950/50 dark:text-zinc-400">
                    <tr>
                      <th scope="col" className="px-5 py-3">Property</th>
                      <th scope="col" className="px-5 py-3">Location</th>
                      <th scope="col" className="px-5 py-3">Rent</th>
                      <th scope="col" className="px-5 py-3">Owner</th>
                      <th scope="col" className="px-5 py-3">Status</th>
                      <th scope="col" className="px-5 py-3">Created</th>
                      <th scope="col" className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                    {properties.items.map((property) => (
                      <tr
                        key={property.id}
                        onClick={() => navigateWithCurtains(`/properties/${property.id}`, 'Property Details')}
                        className="cursor-pointer text-zinc-700 transition-colors hover:bg-zinc-50 dark:text-zinc-200 dark:hover:bg-zinc-800/40"
                      >
                        <td className="px-5 py-4">
                          <Link
                            href={`/properties/${property.id}`}
                            onClick={(e) => {
                              e.preventDefault();
                              e.stopPropagation();
                              navigateWithCurtains(`/properties/${property.id}`, 'Property Details');
                            }}
                            className="inline-flex items-center gap-1.5 font-medium text-zinc-950 hover:text-[#E8510E] dark:text-white dark:hover:text-[#F06A32] transition-colors"
                          >
                            <span>{property.title}</span>
                            <ExternalLink size={12} className="opacity-60 shrink-0" aria-hidden="true" />
                          </Link>
                          <div className="mt-0.5 text-xs text-zinc-500">{displayLabel(property.property_type)}</div>
                        </td>
                        <td className="px-5 py-4">
                          {[property.locality, property.city, property.state].filter(Boolean).join(', ')}
                        </td>
                        <td className="px-5 py-4 whitespace-nowrap">{formatRent(property.monthly_rent)}</td>
                        <td className="px-5 py-4">{property.owner_name || '—'}</td>
                        <td className="px-5 py-4">{displayLabel(property.status)}</td>
                        <td className="px-5 py-4 whitespace-nowrap">{formatDate(property.created_at)}</td>
                        <td className="px-5 py-4 text-right" onClick={(e) => e.stopPropagation()}>
                          <Button
                            type="button"
                            variant="destructive"
                            size="xs"
                            title={`Delete ${property.title}`}
                            onClick={() => setDeleteTarget({ kind: 'property', item: property })}
                            className="cursor-pointer"
                          >
                            <Trash2 size={12} aria-hidden="true" />
                            <span>Delete</span>
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <Pagination
                  currentPage={propertyPage}
                  totalPages={propertiesTotalPages}
                  onChange={setPropertyPage}
                />
              </div>
            )}
          </div>
        )}
      </div>

      <DeleteConfirmModal
        isOpen={Boolean(deleteTarget)}
        title={deleteTarget?.kind === 'user' ? 'Delete User Account?' : 'Delete Property Listing?'}
        description={
          deleteTarget?.kind === 'user' ? (
            <>
              Are you sure you want to permanently delete{' '}
              <strong>{deleteTarget.item.email}</strong>?
            </>
          ) : deleteTarget?.kind === 'property' ? (
            <>
              Are you sure you want to permanently delete{' '}
              <strong>&ldquo;{deleteTarget.item.title}&rdquo;</strong>?
            </>
          ) : null
        }
        warning={
          deleteTarget?.kind === 'user'
            ? 'This permanently removes the user account and all associated property listings and saved records from the database.'
            : 'This will delete the property listing permanently from the database. This action cannot be reversed.'
        }
        confirmLabel={deleteTarget?.kind === 'user' ? 'Delete User' : 'Delete Property'}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        isDeleting={isDeleting}
      />
    </section>
  );
}

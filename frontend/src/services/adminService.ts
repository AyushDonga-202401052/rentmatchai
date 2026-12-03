import { apiRequest } from './apiClient';

export interface AdminUserRecord {
  id: string;
  first_name: string;
  last_name: string | null;
  email: string;
  role: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AdminPropertyRecord {
  id: string;
  title: string;
  property_type: string;
  locality: string | null;
  city: string;
  state: string;
  monthly_rent: number | string;
  owner_name: string;
  status: string;
  created_at: string;
}

export interface AdminPage<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
}

function pageQuery(skip: number, limit: number): string {
  const query = new URLSearchParams({ skip: String(skip), limit: String(limit) });
  return query.toString();
}

export const AdminService = {
  listUsers(token: string, skip: number, limit: number): Promise<AdminPage<AdminUserRecord>> {
    return apiRequest<AdminPage<AdminUserRecord>>(`/admin/users?${pageQuery(skip, limit)}`, { token });
  },

  listProperties(token: string, skip: number, limit: number): Promise<AdminPage<AdminPropertyRecord>> {
    return apiRequest<AdminPage<AdminPropertyRecord>>(`/admin/properties?${pageQuery(skip, limit)}`, { token });
  },

  deleteUser(token: string, userId: string): Promise<void> {
    return apiRequest<void>(`/admin/users/${encodeURIComponent(userId)}`, {
      method: 'DELETE',
      token,
    });
  },

  deleteProperty(token: string, propertyId: string): Promise<void> {
    return apiRequest<void>(`/admin/properties/${encodeURIComponent(propertyId)}`, {
      method: 'DELETE',
      token,
    });
  },
};

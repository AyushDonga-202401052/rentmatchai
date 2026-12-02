import React from 'react';
import { DashboardLayout } from '@/src/components/dashboard';

export const metadata = {
  title: 'Settings',
  description: 'Manage your RentMatch AI profile, personal details, and password settings',
};

export default function SettingsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <DashboardLayout title="Settings">{children}</DashboardLayout>;
}


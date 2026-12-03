'use client';

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { PropertyService } from '../services/propertyService';
import { buildLandlordWhatsAppUrl, formatWhatsAppPhone } from '../utils/whatsapp';
import { PROPERTY_STATUS, USER_ROLES, type Property } from '../constants/initialData';
import { useAuth } from './AuthContext';
import { useToast } from '@/src/components/ui/notifications';

export interface ToastState {
  message: string;
  type: 'success' | 'error' | 'info';
  title?: string;
}

interface PropertyContextValue {
  properties: Property[];
  activeProperties: Property[];
  propertiesLoading: boolean;
  saved: string[];
  refreshProperties: () => Promise<void>;
  toggleSave: (propertyId: string) => void;
  isSaved: (propertyId: string) => boolean;
  toast: ToastState | null;
  showToast: (message: string, type?: 'success' | 'error' | 'info', title?: string) => void;
  clearToast: () => void;

  // Property Form Modal (Create / Edit)
  isPropertyModalOpen: boolean;
  editingProperty: Property | null;
  openAddProperty: () => void;
  openEditProperty: (property: Property) => void;
  closePropertyModal: () => void;
  handlePropertyFormSuccess: (property: Property, message: string) => void;

  // Delete Confirm Modal
  isDeleteModalOpen: boolean;
  deletingProperty: Property | null;
  isDeleting: boolean;
  openDeleteProperty: (property: Property) => void;
  closeDeleteModal: () => void;
  confirmDelete: () => Promise<void>;

  // Enquiry Modal
  isEnquiryModalOpen: boolean;
  enquiryProperty: Property | null;
  openEnquiry: (property: Property) => void;
  closeEnquiryModal: () => void;

  // Property Status Lifecycle Toggle
  togglePropertyStatus: (propertyId: string) => Promise<void>;

  // Mandatory Landlord Phone Prompt
  isPhonePromptOpen: boolean;
  openPhonePrompt: () => void;
  closePhonePrompt: () => void;
}

const PropertyContext = createContext<PropertyContextValue | null>(null);

const UUID_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const getInitialSaved = (): string[] => {
  if (typeof window === 'undefined') return [];
  try {
    const parsed = JSON.parse(localStorage.getItem('rentmatch-saved') || '[]');
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [];
  }
};

const writeSavedLocal = (ids: string[]) => {
  if (typeof window !== 'undefined') {
    localStorage.setItem('rentmatch-saved', JSON.stringify(ids));
  }
};

export function PropertyProvider({ children }: { children: React.ReactNode }) {
  const { user, token, loading: authLoading, isAuthenticated, isLister, openAuthModal } = useAuth();

  const [properties, setProperties] = useState<Property[]>([]);
  const [propertiesLoading, setPropertiesLoading] = useState(true);
  const [saved, setSaved] = useState<string[]>([]);

  // Modals state
  const [isPropertyModalOpen, setIsPropertyModalOpen] = useState(false);
  const [editingProperty, setEditingProperty] = useState<Property | null>(null);

  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [deletingProperty, setDeletingProperty] = useState<Property | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const [isEnquiryModalOpen, setIsEnquiryModalOpen] = useState(false);
  const [enquiryProperty, setEnquiryProperty] = useState<Property | null>(null);

  const [isPhonePromptOpen, setIsPhonePromptOpen] = useState(false);
  const promptedLandlordRef = React.useRef<string | null>(null);

  const { notify } = useToast();

  // Toast State
  const [toast, setToast] = useState<ToastState | null>(null);

  const showToast = useCallback((message: string, type: 'success' | 'error' | 'info' = 'success', title: string = '') => {
    setToast({ message, type, title });
    if (type === 'error') {
      notify.error(message, title || 'Notice');
    } else if (type === 'info') {
      notify.info(message, title || 'Information');
    } else {
      notify.success(message, title || 'Success');
    }
  }, [notify]);

  const clearToast = useCallback(() => {
    setToast(null);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => {
      setToast(null);
    }, 3500);
    return () => clearTimeout(timer);
  }, [toast]);

  // Load properties on mount
  const refreshProperties = useCallback(async () => {
    if (authLoading) return;
    setPropertiesLoading(true);
    try {
      const all = await PropertyService.getAllProperties(token, user);
      setProperties(all);
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to load properties.';
      showToast(message, 'error', 'Property Load Error');
    } finally {
      setPropertiesLoading(false);
    }
  }, [authLoading, token, user, showToast]);

  useEffect(() => {
    void refreshProperties();
  }, [refreshProperties]);

  useEffect(() => {
    if (authLoading) return;
    if (!token || !user) {
      setSaved(getInitialSaved());
      return;
    }

    let active = true;
    const syncKey = `rentmatch-shortlist-synced-${user.id}`;
    const localIds = getInitialSaved().filter((pid) => UUID_REGEX.test(pid));
    const alreadySynced = typeof window !== 'undefined' && localStorage.getItem(syncKey) === '1';

    const loadShortlist = async () => {
      try {
        const remoteIds = !alreadySynced && localIds.length > 0
          ? await PropertyService.syncShortlist(token, localIds)
          : await PropertyService.getShortlist(token);
        if (!active) return;
        if (typeof window !== 'undefined') {
          localStorage.setItem(syncKey, '1');
        }
        setSaved(remoteIds);
        writeSavedLocal(remoteIds);
      } catch {
        if (active) setSaved(getInitialSaved());
      }
    };

    void loadShortlist();
    return () => {
      active = false;
    };
  }, [authLoading, token, user]);

  // Sync shortlist with backend DB when logged in (and localStorage cache)
  const toggleSave = useCallback((propertyId: string) => {
    const exists = saved.includes(propertyId);
    const optimistic = exists ? saved.filter((id) => id !== propertyId) : [...saved, propertyId];
    setSaved(optimistic);
    writeSavedLocal(optimistic);

    if (token && user && UUID_REGEX.test(propertyId)) {
      const request = exists
        ? PropertyService.removeFromShortlist(token, propertyId)
        : PropertyService.addToShortlist(token, propertyId);
      void request
        .then((remoteIds) => {
          setSaved(remoteIds);
          writeSavedLocal(remoteIds);
          showToast(
            exists ? 'Property removed from your shortlist' : 'Property saved to your shortlist!',
            exists ? 'info' : 'success'
          );
        })
        .catch((error: unknown) => {
          setSaved(saved);
          writeSavedLocal(saved);
          const msg = error instanceof Error ? error.message : 'Failed to update shortlist.';
          showToast(msg, 'error', 'Shortlist Error');
        });
      return;
    }

    showToast(
      exists ? 'Property removed from your shortlist' : 'Property saved to your shortlist!',
      exists ? 'info' : 'success'
    );
  }, [saved, token, user, showToast]);

  const isSaved = useCallback((propertyId: string) => {
    return saved.includes(propertyId);
  }, [saved]);

  const openPhonePrompt = useCallback(() => {
    setIsPhonePromptOpen(true);
  }, []);

  const closePhonePrompt = useCallback(() => {
    setIsPhonePromptOpen(false);
  }, []);

  useEffect(() => {
    if (authLoading || !isAuthenticated || !isLister || !user?.id) {
      if (!isAuthenticated) promptedLandlordRef.current = null;
      return;
    }
    if (!formatWhatsAppPhone(user.phone, 10) && promptedLandlordRef.current !== String(user.id)) {
      promptedLandlordRef.current = String(user.id);
      setIsPhonePromptOpen(true);
    }
  }, [authLoading, isAuthenticated, isLister, user]);

  // Add Property Handler
  const openAddProperty = useCallback(() => {
    if (!isAuthenticated) {
      showToast('Please sign in or register as a Property Lister to add a property.', 'info');
      openAuthModal('register', USER_ROLES.PROPERTY_LISTER);
      return;
    }

    if (!isLister) {
      showToast('Role Restricted (403): Only users with the Property Lister role can publish listings.', 'error');
      return;
    }

    if (!formatWhatsAppPhone(user?.phone, 10)) {
      showToast('Please add your WhatsApp / phone number before adding any property.', 'error');
      setIsPhonePromptOpen(true);
      return;
    }

    setEditingProperty(null);
    setIsPropertyModalOpen(true);
  }, [isAuthenticated, isLister, user?.phone, openAuthModal, showToast]);

  // Edit Property Handler
  const openEditProperty = useCallback((property: Property) => {
    if (!user || String(user.id) !== String(property.listerId)) {
      showToast('403 Forbidden: You do not have permission to edit this listing.', 'error');
      return;
    }
    setEditingProperty(property);
    setIsPropertyModalOpen(true);
  }, [user, showToast]);

  const closePropertyModal = useCallback(() => {
    setIsPropertyModalOpen(false);
    setEditingProperty(null);
  }, []);

  const handlePropertyFormSuccess = useCallback((property: Property, message: string) => {
    refreshProperties();
    setIsPropertyModalOpen(false);
    showToast(message || 'Property saved successfully!', 'success');
  }, [refreshProperties, showToast]);

  // Delete Property Handler
  const openDeleteProperty = useCallback((property: Property) => {
    if (!user || String(user.id) !== String(property.listerId)) {
      showToast('403 Forbidden: Only the property owner can delete this listing.', 'error');
      return;
    }
    setDeletingProperty(property);
    setIsDeleteModalOpen(true);
  }, [user, showToast]);

  const closeDeleteModal = useCallback(() => {
    setIsDeleteModalOpen(false);
    setDeletingProperty(null);
  }, []);

  const confirmDelete = useCallback(async () => {
    if (!deletingProperty || !user) return;
    setIsDeleting(true);
    try {
      if (!token) throw new Error('Please sign in again to manage properties.');
      await PropertyService.deleteProperty(token, deletingProperty.id);
      await refreshProperties();
      setIsDeleteModalOpen(false);
      setDeletingProperty(null);
      showToast('Listing permanently deleted.', 'success');
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Failed to delete listing.';
      showToast(errMsg, 'error');
    } finally {
      setIsDeleting(false);
    }
  }, [deletingProperty, user, token, refreshProperties, showToast]);

  // Status toggle handler
  const togglePropertyStatus = useCallback(async (propertyId: string) => {
    if (!user) {
      showToast('Please sign in to manage properties', 'error');
      return;
    }

    try {
      if (!token) throw new Error('Please sign in again to manage properties.');
      const property = properties.find((item) => item.id === propertyId);
      if (!property) throw new Error('Property not found. Refresh and try again.');
      const updated = await PropertyService.togglePropertyStatus(token, property, user);
      await refreshProperties();
      showToast(
        `Listing is now ${updated.status === PROPERTY_STATUS.ACTIVE ? 'Active (Live)' : 'Inactive (Hidden)'}!`,
        'success'
      );
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Failed to update property status.';
      showToast(errMsg, 'error');
    }
  }, [user, token, properties, refreshProperties, showToast]);

  // Open WhatsApp directly with the landlord's phone number and pre-filled message (never open the Send Enquiry modal)
  const openEnquiry = useCallback(async (property: Property) => {
    const directUrl = buildLandlordWhatsAppUrl(property);
    if (directUrl && typeof window !== 'undefined') {
      window.open(directUrl, '_blank', 'noopener,noreferrer');
      return;
    }

    try {
      const freshProperty = await PropertyService.getProperty(property.id, token, user);
      const freshUrl = buildLandlordWhatsAppUrl(freshProperty);
      if (freshUrl && typeof window !== 'undefined') {
        window.open(freshUrl, '_blank', 'noopener,noreferrer');
        return;
      }
    } catch {
      // Ignore refresh error and fall through to toast notice
    }

    showToast(
      'Landlord WhatsApp number is not available for this property yet.',
      'info',
      'WhatsApp Unavailable',
    );
  }, [token, user, showToast]);

  const closeEnquiryModal = useCallback(() => {
    setIsEnquiryModalOpen(false);
    setEnquiryProperty(null);
  }, []);

  const activeProperties = properties.filter((p) => p.status === PROPERTY_STATUS.ACTIVE);

  return (
    <PropertyContext.Provider
      value={{
        properties,
        activeProperties,
        propertiesLoading,
        saved,
        refreshProperties,
        toggleSave,
        isSaved,
        toast,
        showToast,
        clearToast,
        isPropertyModalOpen,
        editingProperty,
        openAddProperty,
        openEditProperty,
        closePropertyModal,
        handlePropertyFormSuccess,
        isDeleteModalOpen,
        deletingProperty,
        isDeleting,
        openDeleteProperty,
        closeDeleteModal,
        confirmDelete,
        isEnquiryModalOpen,
        enquiryProperty,
        openEnquiry,
        closeEnquiryModal,
        togglePropertyStatus,
        isPhonePromptOpen,
        openPhonePrompt,
        closePhonePrompt,
      }}
    >
      {children}
    </PropertyContext.Provider>
  );
}

export function useProperty() {
  const context = useContext(PropertyContext);
  if (!context) {
    throw new Error('useProperty must be used within a PropertyProvider');
  }
  return context;
}

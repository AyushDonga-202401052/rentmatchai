'use client';

import React, { useEffect, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  MapPin,
  Sparkles,
  Heart,
  BedDouble,
  Bath,
  Maximize2,
  CheckCircle2,
  Check,
  MessageCircle,
  Building2,
  Edit3,
  Eye,
  EyeOff,
  Trash2,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
  HelpCircle,
  Images,
  X,
} from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import { useProperty } from '../../../context/PropertyContext';
import { PropertyService, type SavedVisitQuestion } from '../../../services/propertyService';
import { PHOTO_CATEGORIES, PROPERTY_STATUS, type PhotoCategory, type Property, type PropertyPhotoItem } from '../../../constants/initialData';
import { usePageCurtains } from '../../../components/ui/page-curtains';
import { PropertyDetailSkeleton } from '@/src/components/property';
import { BlurFade } from '@/src/components/ui/blur-fade';
import { BorderBeam } from '@/src/components/ui/border-beam';
import { Button } from '@/src/components/ui/button';
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from '@/src/components/ui/card';

const money = (n: number) => '₹' + Number(n).toLocaleString('en-IN');

function PropertyDetailsContent() {
  const router = useRouter();
  const params = useParams();
  const id = params?.id as string;
  const { navigateWithCurtains } = usePageCurtains();

  const { user, token, isLister, loading: authLoading, openAuthModal } = useAuth();
  const userId = user ? String(user.id) : null;
  const {
    properties,
    propertiesLoading,
    saved,
    toggleSave,
    openEditProperty,
    togglePropertyStatus,
    openDeleteProperty,
    openEnquiry,
    showToast,
  } = useProperty();

  const [activeImageIndex, setActiveImageIndex] = useState(0);
  const [isAllPhotosOpen, setIsAllPhotosOpen] = useState(false);
  const [activePhotoCategory, setActivePhotoCategory] = useState<PhotoCategory>('all');
  const [fetchedProperty, setFetchedProperty] = useState<Property | null>(null);
  const [isFetchingProperty, setIsFetchingProperty] = useState(false);
  const [savedQuestions, setSavedQuestions] = useState<{
    propertyId: string;
    userId: string;
    questions: SavedVisitQuestion[];
    error?: string;
  } | null>(null);
  const [savedQuestionsLoadingFor, setSavedQuestionsLoadingFor] = useState<{
    propertyId: string;
    userId: string;
  } | null>(null);
  const currentPropertyId = useRef(id);
  const currentUserId = useRef(userId);

  const property = properties.find((p) => String(p.id) === String(id))
    || (String(fetchedProperty?.id) === String(id) ? fetchedProperty : null);
  const isPropertySaved = property ? saved.includes(property.id) : saved.includes(id);

  useEffect(() => {
    currentPropertyId.current = id;
  }, [id]);

  useEffect(() => {
    currentUserId.current = userId;
  }, [userId]);

  useEffect(() => {
    if (!token || !userId || !isPropertySaved) {
      setSavedQuestions(null);
      setSavedQuestionsLoadingFor(null);
      return;
    }

    let active = true;
    setSavedQuestions({ propertyId: id, userId, questions: [] });
    setSavedQuestionsLoadingFor({ propertyId: id, userId });
    void PropertyService.getSavedVisitQuestions(token, id)
      .then((questions) => {
        if (active) setSavedQuestions({ propertyId: id, userId, questions });
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof Error ? error.message : 'Failed to load saved visit questions.';
        setSavedQuestions({ propertyId: id, userId, questions: [], error: message });
      })
      .finally(() => {
        if (active) setSavedQuestionsLoadingFor(null);
      });

    return () => {
      active = false;
    };
  }, [id, token, userId, isPropertySaved]);

  const handleRemoveSavedQuestion = async (questionId: string) => {
    if (!token || !user) return;
    const targetPropertyId = id;
    const activeUserId = String(user.id);
    try {
      await PropertyService.deleteSavedVisitQuestion(token, targetPropertyId, questionId);
      if (currentPropertyId.current !== targetPropertyId || currentUserId.current !== activeUserId) return;
      setSavedQuestions((current) => current?.propertyId === targetPropertyId && current.userId === activeUserId
        ? { ...current, questions: current.questions.filter((question) => question.id !== questionId) }
        : current);
      showToast('Saved visit question removed.', 'success');
    } catch (error: unknown) {
      if (currentPropertyId.current !== targetPropertyId || currentUserId.current !== activeUserId) return;
      const message = error instanceof Error ? error.message : 'Failed to remove saved visit question.';
      showToast(message, 'error', 'Remove Question Error');
    }
  };

  useEffect(() => {
    if (propertiesLoading || properties.some((item) => String(item.id) === String(id))) return;
    let active = true;
    setIsFetchingProperty(true);
    PropertyService.getProperty(id, token, user)
      .then((result) => {
        if (active) setFetchedProperty(result);
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof Error ? error.message : 'Failed to load property.';
        if (!message.includes('404')) showToast(message, 'error', 'Property Load Error');
        setFetchedProperty(null);
      })
      .finally(() => {
        if (active) setIsFetchingProperty(false);
      });
    return () => {
      active = false;
    };
  }, [id, properties, propertiesLoading, token, user, showToast]);

  if (!property && (propertiesLoading || isFetchingProperty)) {
    return <PropertyDetailSkeleton />;
  }

  if (!property) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-24 sm:py-32 text-center">
        <div className="w-14 h-14 rounded-2xl bg-zinc-100 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 flex items-center justify-center mx-auto mb-4 text-zinc-400">
          <Building2 size={24} />
        </div>
        <h2 className="text-2xl font-black text-zinc-950 dark:text-white tracking-tight mb-2">
          Property Not Found
        </h2>
        <p className="text-sm text-zinc-600 dark:text-zinc-400 max-w-md mx-auto mb-6">
          The listing you are looking for does not exist or may have been deleted.
        </p>
        <button
          type="button"
          className="inline-flex items-center gap-2 rounded-full bg-zinc-950 hover:bg-zinc-800 dark:bg-white dark:hover:bg-zinc-200 text-white dark:text-zinc-950 font-bold px-6 py-2.5 text-xs shadow-xs active:scale-95 transition-all cursor-pointer"
          onClick={() => navigateWithCurtains('/dashboard/explore', 'Find Properties')}
        >
          <ArrowLeft size={14} /> Return to Find Properties
        </button>
      </div>
    );
  }

  const isSaved = saved.includes(property.id);
  const isOwner = Boolean(user && String(user.id) === String(property.listerId));
  const isInactive = property.status === PROPERTY_STATUS.INACTIVE;
  const savedUserId = user ? String(user.id) : null;
  const savedForProperty = savedQuestions?.propertyId === id && savedQuestions.userId === savedUserId
    ? savedQuestions
    : null;
  const isLoadingSavedQuestions = Boolean(
    savedUserId
    && savedQuestionsLoadingFor?.propertyId === id
    && savedQuestionsLoadingFor.userId === savedUserId,
  );

  const allPhotoItems: PropertyPhotoItem[] = property.galleryImages?.length
    ? property.galleryImages
    : (property.gallery?.length ? property.gallery : [property.image]).map((url) => ({
        imageUrl: url,
        category: 'all' as PhotoCategory,
      }));
  const images = allPhotoItems.map((item) => item.imageUrl);
  const safeImageIndex = images.length > 0 ? activeImageIndex % images.length : 0;
  const activePhotoItem = allPhotoItems[safeImageIndex];
  const activeCategoryLabel =
    PHOTO_CATEGORIES.find((c) => c.id === activePhotoItem?.category)?.label || 'Verified property photo';
  const modalPhotoItems = activePhotoCategory === 'all'
    ? allPhotoItems
    : allPhotoItems.filter((item) => item.category === activePhotoCategory);

  const nextImage = () => {
    if (images.length === 0) return;
    setActiveImageIndex((prev) => (prev + 1) % images.length);
  };

  const prevImage = () => {
    if (images.length === 0) return;
    setActiveImageIndex((prev) => (prev - 1 + images.length) % images.length);
  };

  return (
    <div className="min-h-screen bg-background text-foreground pb-24 sm:pb-32">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-6 sm:pt-8">
        {/* Back Navigation Bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-2.5">
          <button
            type="button"
            className="inline-flex items-center gap-2 text-xs font-semibold text-zinc-600 dark:text-zinc-400 hover:text-zinc-950 dark:hover:text-white transition-colors cursor-pointer py-1.5 px-3 rounded-full hover:bg-zinc-100 dark:hover:bg-zinc-900 active:scale-95"
            onClick={() => {
              if (typeof window !== 'undefined' && window.history.length > 1) {
                router.back();
              } else {
                navigateWithCurtains('/dashboard/explore', 'Find Properties');
              }
            }}
          >
            <ArrowLeft size={14} />
            <span>Back to results</span>
          </button>

          <div className="flex items-center gap-2">
            {property.match && (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-zinc-950 text-white dark:bg-white dark:text-zinc-950 shadow-2xs">
                <Sparkles size={12} />
                <span>{property.match}% match</span>
              </span>
            )}
            <button
              type="button"
              className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border text-xs font-semibold transition-all active:scale-95 cursor-pointer shadow-2xs ${
                isSaved
                  ? 'border-zinc-950 bg-zinc-950 text-white dark:border-white dark:bg-white dark:text-zinc-950'
                  : 'border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-zinc-800 dark:text-zinc-200 hover:border-zinc-400'
              }`}
              onClick={() => toggleSave(property.id)}
            >
              <Heart size={14} fill={isSaved ? 'currentColor' : 'none'} />
              <span>{isSaved ? 'Saved to shortlist' : 'Save home'}</span>
            </button>
          </div>
        </div>

        {/* Owner Management Notification Banner */}
        {isOwner && (
          <div className="mb-8 p-4 sm:p-5 rounded-3xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/60 flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-sm">
            <div className="flex items-start gap-3.5">
              <div className="p-2.5 rounded-2xl bg-zinc-950 text-white dark:bg-white dark:text-zinc-950 shrink-0">
                <Building2 size={18} />
              </div>
              <div>
                <strong className="block text-sm font-bold text-zinc-950 dark:text-white">
                  Owner Mode: You own this listing.
                </strong>
                <span className="text-xs text-zinc-600 dark:text-zinc-400 mt-0.5 block">
                  Current status is <strong className="text-zinc-900 dark:text-zinc-200">{property.status}</strong>.{' '}
                  {isInactive
                    ? 'This listing is hidden from public tenants.'
                    : 'This listing is live on the public feed.'}
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 self-start md:self-auto">
              <button
                type="button"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 hover:bg-zinc-100 dark:hover:bg-zinc-700 text-xs font-semibold text-zinc-800 dark:text-zinc-200 transition-all active:scale-95 cursor-pointer"
                onClick={() => openEditProperty(property)}
              >
                <Edit3 size={13} /> Edit Details
              </button>
              <button
                type="button"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 hover:bg-zinc-100 dark:hover:bg-zinc-700 text-xs font-semibold text-zinc-800 dark:text-zinc-200 transition-all active:scale-95 cursor-pointer"
                onClick={() => togglePropertyStatus(property.id)}
              >
                {isInactive ? (
                  <>
                    <Eye size={13} /> Reactivate
                  </>
                ) : (
                  <>
                    <EyeOff size={13} /> Deactivate
                  </>
                )}
              </button>
              <button
                type="button"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-red-200 dark:border-red-900/50 bg-red-50 dark:bg-red-950/30 text-red-600 dark:text-red-400 hover:bg-red-100 text-xs font-semibold transition-all active:scale-95 cursor-pointer"
                onClick={() => openDeleteProperty(property)}
              >
                <Trash2 size={13} /> Delete
              </button>
            </div>
          </div>
        )}

        {/* Header Title Section */}
        <div className="mb-8">
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-wider mb-2">
            <MapPin size={13} className="text-zinc-400" />
            <span>{[property.addressLine, property.location].filter(Boolean).join(', ')}</span>
          </div>
          <h1 className="text-2xl sm:text-4xl lg:text-5xl font-black text-zinc-950 dark:text-white tracking-[-0.025em] mb-3 leading-tight break-words">
            {property.title}
          </h1>
          <p className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-400 font-medium">
            {property.propertyType} · {property.bedrooms} bedrooms · {property.bathrooms || 1} bathrooms · {property.sqft || 900} sq ft
          </p>
        </div>

        {/* Gallery Section */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mb-12">
          {/* Main Photo Container */}
          <div className="lg:col-span-8 relative aspect-[16/10] sm:aspect-[16/9] rounded-3xl overflow-hidden border border-zinc-200/80 dark:border-zinc-800/80 bg-zinc-100 dark:bg-zinc-900 shadow-sm group">
            <img
              src={images[safeImageIndex] || property.image}
              alt={`${property.title} - ${activeCategoryLabel}`}
              className="h-full w-full object-cover transition-transform duration-500 ease-out"
            />

            {/* Photo Arrows */}
            {images.length > 1 && (
              <>
                <button
                  type="button"
                  onClick={prevImage}
                  aria-label="Previous photo"
                  className="absolute left-4 top-1/2 -translate-y-1/2 h-9 w-9 rounded-full bg-white/85 dark:bg-zinc-950/85 backdrop-blur-md border border-white/20 dark:border-zinc-800 text-zinc-900 dark:text-white flex items-center justify-center opacity-85 hover:opacity-100 transition-all active:scale-90 shadow-md cursor-pointer"
                >
                  <ChevronLeft size={18} />
                </button>
                <button
                  type="button"
                  onClick={nextImage}
                  aria-label="Next photo"
                  className="absolute right-4 top-1/2 -translate-y-1/2 h-9 w-9 rounded-full bg-white/85 dark:bg-zinc-950/85 backdrop-blur-md border border-white/20 dark:border-zinc-800 text-zinc-900 dark:text-white flex items-center justify-center opacity-85 hover:opacity-100 transition-all active:scale-90 shadow-md cursor-pointer"
                >
                  <ChevronRight size={18} />
                </button>
              </>
            )}

            <div className="absolute top-4 left-4 inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold bg-white/90 dark:bg-zinc-950/90 text-zinc-950 dark:text-white backdrop-blur-md border border-white/20 dark:border-zinc-800 shadow-xs">
              <ShieldCheck size={13} />
              <span>{activePhotoItem && activePhotoItem.category !== 'all' ? activeCategoryLabel : 'Verified property photo'}</span>
            </div>

            <div className="absolute bottom-4 right-4 flex items-center gap-2">
              {images.length > 1 && (
                <span className="px-3 py-1.5 rounded-full text-[11px] font-mono font-bold bg-black/65 backdrop-blur-md text-white border border-white/10 shadow-xs">
                  {safeImageIndex + 1} / {images.length}
                </span>
              )}
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => {
                  setActivePhotoCategory('all');
                  setIsAllPhotosOpen(true);
                }}
                className="rounded-full bg-white/90 hover:bg-white text-zinc-950 dark:bg-zinc-950/90 dark:hover:bg-zinc-950 dark:text-white backdrop-blur-md border border-white/20 dark:border-zinc-800 shadow-md cursor-pointer"
              >
                <Images size={14} />
                <span>See all photos</span>
              </Button>
            </div>
          </div>

          {/* Side Thumbnail & Host Card */}
          <div className="lg:col-span-4 flex flex-col gap-4">
            <div
              className="relative aspect-[16/10] sm:aspect-[16/8] lg:aspect-auto lg:flex-1 rounded-3xl overflow-hidden border border-zinc-200/80 dark:border-zinc-800/80 bg-zinc-100 dark:bg-zinc-900 cursor-pointer group"
              onClick={() => images.length > 0 && setActiveImageIndex((1) % images.length)}
            >
              <img
                src={images[1] || images[0] || property.image}
                alt="Secondary property view"
                className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
              />
              <span className="absolute bottom-3 left-3 text-[10px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-md bg-black/60 backdrop-blur-md text-white">
                {PHOTO_CATEGORIES.find((c) => c.id === allPhotoItems[1]?.category)?.label || 'Gallery view'}
              </span>
            </div>

            <div className="p-5 rounded-3xl border border-zinc-200/80 dark:border-zinc-800/80 bg-zinc-50/70 dark:bg-zinc-950/70 backdrop-blur-sm flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-2xl bg-zinc-950 text-white dark:bg-white dark:text-zinc-950 flex items-center justify-center shrink-0 font-bold text-sm shadow-2xs">
                <Building2 size={20} />
              </div>
              <div className="min-w-0 flex-1">
                <b className="block text-xs font-bold text-zinc-950 dark:text-white truncate">
                  {property.propertyType || 'Apartment'} in {property.location}
                </b>
                <small className="block text-[11px] text-zinc-500 dark:text-zinc-400 truncate mt-0.5">
                  Lister: {property.listerName || 'Verified Host'}
                </small>
              </div>
            </div>
          </div>
        </div>

        {/* Content Columns: Left Details + Right Sticky Rent Box */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10">
          <div className="lg:col-span-8 space-y-10">
            {/* Section 1: The Space */}
            <section className="p-5 sm:p-9 rounded-3xl border border-border bg-card shadow-xs">
              <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-400 dark:text-zinc-500 block mb-1">
                THE SPACE
              </span>
              <h2 className="text-xl sm:text-2xl font-black text-zinc-950 dark:text-white tracking-tight mb-4">
                About this rental
              </h2>
              <p className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-400 leading-relaxed mb-8">
                {property.description}
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-6 border-t border-zinc-100 dark:border-zinc-850">
                <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200/50 dark:border-zinc-800">
                  <BedDouble className="text-zinc-500 mb-2" size={20} />
                  <b className="block text-sm font-bold text-zinc-950 dark:text-white">
                    {property.bedrooms} Bedrooms
                  </b>
                  <small className="block text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                    Living &amp; sleeping rooms
                  </small>
                </div>
                <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200/50 dark:border-zinc-800">
                  <Bath className="text-zinc-500 mb-2" size={20} />
                  <b className="block text-sm font-bold text-zinc-950 dark:text-white">
                    {property.bathrooms || 1} Bathrooms
                  </b>
                  <small className="block text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                    Private sanitary spaces
                  </small>
                </div>
                <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200/50 dark:border-zinc-800">
                  <Maximize2 className="text-zinc-500 mb-2" size={20} />
                  <b className="block text-sm font-bold text-zinc-950 dark:text-white">
                    {property.sqft || 900} sq ft
                  </b>
                  <small className="block text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                    Approx carpet area
                  </small>
                </div>
              </div>
            </section>

            {/* Section 2: Amenities */}
            <section className="p-5 sm:p-9 rounded-3xl border border-border bg-card shadow-xs">
              <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-400 dark:text-zinc-500 block mb-1">
                AMENITIES &amp; SPECIFICATIONS
              </span>
              <h2 className="text-xl sm:text-2xl font-black text-zinc-950 dark:text-white tracking-tight mb-6">
                Included features
              </h2>
              <div className="flex flex-wrap gap-2.5">
                {Array.from(
                  new Set([...(property.amenities || []), property.furnishing, property.availableFrom].filter(Boolean))
                ).map((item) => (
                    <span
                      key={item}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold bg-zinc-50 dark:bg-zinc-900 border border-zinc-200/70 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200"
                    >
                      <CheckCircle2 size={14} className="text-zinc-950 dark:text-white shrink-0" />
                      <span>{item}</span>
                    </span>
                  )
                )}
              </div>
            </section>

            {/* Section 3: Match Explanation (AI Concept) */}
            <section className="p-7 sm:p-9 rounded-3xl border border-zinc-200/80 dark:border-zinc-800/80 bg-zinc-50/50 dark:bg-zinc-950/50 shadow-xs flex items-start gap-4">
              <div className="p-3 rounded-2xl bg-zinc-950 text-white dark:bg-white dark:text-zinc-950 shrink-0">
                <Sparkles size={20} />
              </div>
              <div className="flex-1">
                <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-400 dark:text-zinc-500 block mb-1">
                  MATCH EXPLANATION · AI CONCEPT
                </span>
                <h2 className="text-xl font-black text-zinc-950 dark:text-white tracking-tight mb-2">
                  Why this home could fit
                </h2>
                <p className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-400 leading-relaxed mb-4">
                  Calculated weighted fit based on rent within budget, preferred location, and specified amenities.
                </p>
                <div className="flex flex-wrap gap-2">
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-white dark:bg-zinc-900 border border-zinc-200/80 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200">
                    <Check size={12} className="text-zinc-950 dark:text-white" />
                    <span>Rent at {money(property.rent)}/mo</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-white dark:bg-zinc-900 border border-zinc-200/80 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200">
                    <Check size={12} className="text-zinc-950 dark:text-white" />
                    <span>{property.bedrooms} BHK spacious layout</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-white dark:bg-zinc-900 border border-zinc-200/80 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200">
                    <Check size={12} className="text-zinc-950 dark:text-white" />
                    <span>{property.commute || 'Convenient transit access'}</span>
                  </span>
                </div>
              </div>
            </section>

            {/* Section 4: Visit Checklist Questions (Tenant-only AI feature) */}
            {!isLister && (
            <Card className="rounded-3xl p-5 sm:p-9 shadow-xs ring-border">
              <CardHeader className="px-0 pt-0">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-400 dark:text-zinc-500 block mb-1">
                      BE PREPARED FOR A VISIT
                    </span>
                    <CardTitle className="text-xl sm:text-2xl font-black text-zinc-950 dark:text-white tracking-tight">
                      Landlord Visit Questions
                    </CardTitle>
                  </div>
                  {isSaved && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        navigateWithCurtains(
                          `/dashboard/ai-search?propertyId=${encodeURIComponent(property.id)}`,
                          'RentmatchAI',
                        )
                      }
                      className="rounded-full cursor-pointer"
                    >
                      <Sparkles size={14} />
                      <span>Ask in RentmatchAI</span>
                    </Button>
                  )}
                </div>
                <CardDescription className="text-xs sm:text-sm mt-1">
                  {isSaved
                    ? 'Questions you generated in RentmatchAI and saved for your visit.'
                    : 'Save the property to generate the questions'}
                </CardDescription>
              </CardHeader>

              <CardContent className="px-0 pb-0">
                {!isSaved ? (
                  <div className="rounded-2xl border border-dashed border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-zinc-950/40 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div className="space-y-1">
                      <p className="text-sm font-bold text-zinc-950 dark:text-white">
                        Save the property to generate the questions
                      </p>
                      <p className="text-xs text-zinc-600 dark:text-zinc-400">
                        Shortlist this property first, then ask RentmatchAI to generate and save landlord visit questions.
                      </p>
                    </div>
                    <Button
                      type="button"
                      onClick={() => toggleSave(property.id)}
                      className="rounded-full shrink-0 cursor-pointer"
                    >
                      <Heart size={14} />
                      <span>Save to shortlist</span>
                    </Button>
                  </div>
                ) : !user || authLoading ? (
                  <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-500 dark:text-zinc-400">
                    <span>Sign in to view your saved visit questions.</span>
                    <Button
                      type="button"
                      variant="link"
                      size="xs"
                      onClick={() => openAuthModal('login')}
                      disabled={authLoading}
                      className="px-0 cursor-pointer"
                    >
                      Sign in
                    </Button>
                  </div>
                ) : isLoadingSavedQuestions ? (
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">Loading saved questions…</p>
                ) : savedForProperty?.error ? (
                  <p role="alert" className="text-xs text-red-600 dark:text-red-400">
                    {savedForProperty.error}
                  </p>
                ) : savedForProperty?.questions.length ? (
                  <ul className="space-y-2.5">
                    {savedForProperty.questions.map((question) => (
                      <li
                        key={question.id}
                        className="flex items-start gap-3 rounded-2xl border border-zinc-200/80 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-950/40 p-3.5 text-xs sm:text-sm text-zinc-700 dark:text-zinc-300"
                      >
                        <HelpCircle size={15} className="mt-0.5 shrink-0 text-zinc-400" />
                        <span className="flex-1">{question.question_text}</span>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-xs"
                          aria-label="Remove saved question"
                          title="Remove saved question"
                          className="shrink-0 text-zinc-400 hover:text-red-600 cursor-pointer"
                          onClick={() => void handleRemoveSavedQuestion(question.id)}
                        >
                          <Trash2 size={14} />
                        </Button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <div className="rounded-2xl border border-zinc-200/80 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-950/40 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <p className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-400">
                      No questions saved for this property yet. Use RentmatchAI to generate visit questions and save them here.
                    </p>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() =>
                        navigateWithCurtains(
                          `/dashboard/ai-search?propertyId=${encodeURIComponent(property.id)}`,
                          'RentmatchAI',
                        )
                      }
                      className="rounded-full shrink-0 cursor-pointer"
                    >
                      <Sparkles size={14} />
                      <span>Generate in RentmatchAI</span>
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
            )}
          </div>

          {/* Right Sticky Rent Box */}
          <aside className="lg:col-span-4">
            <BlurFade delay={0.2} inView>
              <div className="sticky top-24 relative overflow-hidden rounded-3xl border border-border bg-card p-6 sm:p-8 shadow-xl shadow-zinc-950/5 dark:shadow-black/50">
                <BorderBeam
                  size={80}
                  duration={7}
                  colorFrom="#E8510E"
                  colorTo="#F06A32"
                  borderWidth={1.5}
                />
                <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-400 dark:text-zinc-500 block mb-1">
                  MONTHLY RENT
                </span>
              <div className="text-3xl font-black text-zinc-950 dark:text-white tracking-tight mb-6 tabular-nums">
                {money(property.rent)}{' '}
                <span className="text-xs font-normal text-zinc-500 dark:text-zinc-400">/ month</span>
              </div>

              <div className="space-y-3.5 py-4 border-y border-zinc-100 dark:border-zinc-850 text-xs mb-6">
                <div className="flex items-center justify-between gap-4 text-zinc-600 dark:text-zinc-400">
                  <span className="shrink-0">Security deposit</span>
                  <b className="text-zinc-950 dark:text-white tabular-nums text-right">
                    {money(property.deposit || property.rent * 2)}
                  </b>
                </div>

                <div className="flex items-center justify-between gap-4 text-zinc-600 dark:text-zinc-400">
                  <span className="shrink-0">Furnishing</span>
                  <b className="text-zinc-950 dark:text-white text-right">{property.furnishing}</b>
                </div>

                <div className="flex items-center justify-between gap-4 text-zinc-600 dark:text-zinc-400">
                  <span className="shrink-0">Availability</span>
                  <b className="text-zinc-950 dark:text-white text-right">{property.availableFrom || 'Available now'}</b>
                </div>

                <div className="flex items-center justify-between gap-4 text-zinc-600 dark:text-zinc-400">
                  <span className="shrink-0">Lister Name</span>
                  <b className="text-zinc-950 dark:text-white text-right break-words min-w-0">{property.listerName || 'Verified Lister'}</b>
                </div>

                <div className="flex items-center justify-between gap-4 text-zinc-600 dark:text-zinc-400">
                  <span className="shrink-0">Commute estimate</span>
                  <b className="text-zinc-950 dark:text-white text-right break-words min-w-0">{property.commute || '15-20 min'}</b>
                </div>
              </div>

              <div className="space-y-2.5">
                <button
                  type="button"
                  className="w-full inline-flex items-center justify-center gap-2 py-3 px-6 rounded-full bg-zinc-950 hover:bg-zinc-800 dark:bg-white dark:hover:bg-zinc-200 text-white dark:text-zinc-950 text-xs font-bold tracking-tight shadow-md transition-all active:scale-95 cursor-pointer"
                  onClick={() => openEnquiry(property)}
                >
                  <MessageCircle size={15} /> Contact / Enquire
                </button>

                <button
                  type="button"
                  className={`w-full inline-flex items-center justify-center gap-2 py-3 px-6 rounded-full border text-xs font-bold tracking-tight transition-all active:scale-95 cursor-pointer ${
                    isSaved
                      ? 'border-zinc-950 bg-zinc-950 text-white dark:border-white dark:bg-white dark:text-zinc-950'
                      : 'border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900 text-zinc-800 dark:text-zinc-200 hover:border-zinc-400'
                  }`}
                  onClick={() => toggleSave(property.id)}
                >
                  <Heart size={15} fill={isSaved ? 'currentColor' : 'none'} />
                  <span>{isSaved ? 'Saved to shortlist' : 'Save to shortlist'}</span>
                </button>
              </div>

              {isOwner && (
                <div className="mt-6 pt-5 border-t border-zinc-100 dark:border-zinc-850">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400 block mb-2.5">
                    Lister Quick Actions
                  </span>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      className="inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs font-semibold text-zinc-800 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-colors cursor-pointer"
                      onClick={() => openEditProperty(property)}
                    >
                      <Edit3 size={13} /> Edit Listing Details
                    </button>
                    <button
                      type="button"
                      className="inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs font-semibold text-zinc-800 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-colors cursor-pointer"
                      onClick={() => togglePropertyStatus(property.id)}
                    >
                      {isInactive ? 'Reactivate Property' : 'Deactivate Listing'}
                    </button>
                  </div>
                </div>
              )}
            </div>
            </BlurFade>
          </aside>
        </div>
      </div>

      {/* All Photos Gallery Modal (Grouped by Room Category) */}
      {isAllPhotosOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/70 backdrop-blur-md overflow-hidden"
          onClick={() => setIsAllPhotosOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Property Photos Gallery"
            className="relative w-full max-w-5xl rounded-3xl border border-border bg-card shadow-2xl flex flex-col max-h-[90svh] overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex flex-wrap items-center justify-between gap-3 p-4 sm:p-6 border-b border-border shrink-0">
              <div>
                <h2 className="text-lg sm:text-xl font-black text-foreground tracking-tight">
                  Property Photos
                </h2>
                <p className="text-xs text-muted-foreground">
                  {property.title} · {allPhotoItems.length} {allPhotoItems.length === 1 ? 'photo' : 'photos'}
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="icon-sm"
                onClick={() => setIsAllPhotosOpen(false)}
                aria-label="Close photos gallery"
                className="rounded-full cursor-pointer"
              >
                <X size={16} />
              </Button>
            </div>

            <div className="px-4 sm:px-6 pt-3 pb-2 border-b border-border/60 flex flex-wrap items-center gap-1.5 shrink-0">
              {PHOTO_CATEGORIES.map((cat) => {
                const count = cat.id === 'all'
                  ? allPhotoItems.length
                  : allPhotoItems.filter((item) => item.category === cat.id).length;
                const isSelected = activePhotoCategory === cat.id;
                return (
                  <Button
                    key={cat.id}
                    type="button"
                    size="xs"
                    variant={isSelected ? 'default' : 'outline'}
                    onClick={() => setActivePhotoCategory(cat.id)}
                    className="rounded-full cursor-pointer"
                  >
                    <span>{cat.label}</span>
                    <span
                      className={`ml-1 px-1.5 py-0.2 rounded-full text-[10px] tabular-nums ${
                        isSelected
                          ? 'bg-background/20 text-current'
                          : 'bg-muted text-muted-foreground'
                      }`}
                    >
                      {count}
                    </span>
                  </Button>
                );
              })}
            </div>

            <div className="flex-1 overflow-y-auto p-4 sm:p-6">
              {modalPhotoItems.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {modalPhotoItems.map((item, idx) => {
                    const label = PHOTO_CATEGORIES.find((c) => c.id === item.category)?.label || 'All photos';
                    const mainIdx = allPhotoItems.indexOf(item);
                    return (
                      <div
                        key={item.id || `${item.category}-${idx}`}
                        onClick={() => {
                          if (mainIdx >= 0) setActiveImageIndex(mainIdx);
                          setIsAllPhotosOpen(false);
                        }}
                        className="relative aspect-[4/3] rounded-2xl overflow-hidden border border-border bg-muted cursor-pointer group"
                      >
                        <img
                          src={item.imageUrl}
                          alt={`${property.title} - ${label}`}
                          className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
                        />
                        <span className="absolute bottom-2.5 left-2.5 px-2.5 py-0.5 rounded-md bg-black/70 text-white text-[11px] font-semibold">
                          {label}
                        </span>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="py-16 text-center text-zinc-500 dark:text-zinc-400">
                  <p className="text-sm font-semibold text-foreground">
                    No photos uploaded in {PHOTO_CATEGORIES.find((c) => c.id === activePhotoCategory)?.label} yet
                  </p>
                  <Button
                    type="button"
                    variant="outline"
                    size="xs"
                    onClick={() => setActivePhotoCategory('all')}
                    className="mt-3 rounded-full cursor-pointer"
                  >
                    View All photos
                  </Button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function PropertyDetailsRoute() {
  return (
    <React.Suspense fallback={<PropertyDetailSkeleton />}>
      <PropertyDetailsContent />
    </React.Suspense>
  );
}

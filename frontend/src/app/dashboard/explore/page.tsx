'use client';

import React, { useState, useMemo, useEffect, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Search,
  SlidersHorizontal,
  RotateCcw,
  X,
  MapPin,
  ShieldCheck,
  ArrowUpDown,
  Check,
  Compass,
} from 'lucide-react';
import { PropertyCard, PropertyGridSkeleton } from '@/src/components/property';
import { Skeleton } from '@/src/components/ui/skeleton';
import { useAuth } from '@/src/context/AuthContext';
import { useProperty } from '@/src/context/PropertyContext';
import { PropertyService } from '@/src/services/propertyService';
import { AVAILABLE_AMENITIES, type Property } from '@/src/constants/initialData';
import { usePageCurtains } from '@/src/components/ui/page-curtains';
import { Button } from '@/src/components/ui/button';

const DEFAULT_CITIES = [
  'All Cities',
  'Bengaluru',
  'Mumbai',
  'Delhi NCR',
  'Hyderabad',
  'Pune',
  'Chennai',
  'Ahmedabad',
  'Jaipur',
];

const BHK_OPTIONS = ['Any', '1', '2', '3+'];

const FURNISHING_OPTIONS = [
  'Any',
  'Fully furnished',
  'Semi-furnished',
  'Unfurnished',
];

const SORT_OPTIONS = [
  { label: 'Best match', value: 'Best match' },
  { label: 'Lowest rent', value: 'Lowest rent' },
  { label: 'Highest rent', value: 'Highest rent' },
  { label: 'Commute time', value: 'Commute time' },
];

function DashboardExploreContent() {
  const searchParams = useSearchParams();
  const { user, token } = useAuth();
  const { activeProperties, saved, toggleSave, showToast } = useProperty();
  const { navigateWithCurtains } = usePageCurtains();

  const [mounted, setMounted] = useState(false);
  const initialQuery = searchParams.get('query') || '';
  const initialLocation = searchParams.get('location') || '';
  const initialBudget = searchParams.get('budget') || '';

  const [query, setQuery] = useState(initialQuery);
  const [selectedArea, setSelectedArea] = useState(initialLocation ? initialLocation : 'All Cities');
  const [minBudget, setMinBudget] = useState('');
  const [maxBudget, setMaxBudget] = useState(initialBudget);
  const [bedrooms, setBedrooms] = useState('Any');
  const [furnishing, setFurnishing] = useState('Any');
  const [selectedAmenities, setSelectedAmenities] = useState<string[]>([]);
  const [amenityFilteredProperties, setAmenityFilteredProperties] = useState<Property[] | null>(null);
  const [amenitiesLoading, setAmenitiesLoading] = useState(false);
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [sort, setSort] = useState('Best match');
  const [showFilters, setShowFilters] = useState(true);

  const areaChips = useMemo(() => {
    const cities = new Set<string>();
    for (const p of activeProperties) {
      const parts = (p.location || '').split(',').map((s) => s.trim()).filter(Boolean);
      const city = parts[parts.length - 1];
      if (city) cities.add(city);
    }
    if (cities.size === 0) return DEFAULT_CITIES;
    if (selectedArea !== 'All Cities') cities.add(selectedArea);
    return ['All Cities', ...Array.from(cities)];
  }, [activeProperties, selectedArea]);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (selectedAmenities.length === 0) {
      setAmenityFilteredProperties(null);
      setAmenitiesLoading(false);
      return;
    }

    let active = true;
    setAmenitiesLoading(true);
    void PropertyService.getAllProperties(token, user, { amenities: selectedAmenities })
      .then((filtered) => {
        if (active) setAmenityFilteredProperties(filtered);
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof Error ? error.message : 'Failed to filter properties by amenities.';
        showToast(message, 'error', 'Amenity Filter Error');
      })
      .finally(() => {
        if (active) setAmenitiesLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedAmenities, token, user, activeProperties, showToast]);

  const toggleAmenity = (amenity: string) => {
    setSelectedAmenities((prev) =>
      prev.includes(amenity) ? prev.filter((item) => item !== amenity) : [...prev, amenity]
    );
  };

  // Filter & Sort properties
  const results = useMemo(() => {
    const sourceList = amenityFilteredProperties ?? activeProperties;
    const list = sourceList.filter((p) => {
      // 1. Location match
      const locMatch =
        selectedArea === 'All Cities' ||
        p.location.toLowerCase().includes(selectedArea.toLowerCase());

      // 2. Budget match (Min to Max)
      const minVal = minBudget.trim() !== '' && !Number.isNaN(Number(minBudget)) ? Number(minBudget) : null;
      const maxVal = maxBudget.trim() !== '' && !Number.isNaN(Number(maxBudget)) ? Number(maxBudget) : null;
      const budgetMatch =
        (minVal === null || p.rent >= minVal) &&
        (maxVal === null || p.rent <= maxVal);

      // 3. Bedrooms match
      const bedMatch =
        bedrooms === 'Any' ||
        (bedrooms === '3+' ? p.bedrooms >= 3 : p.bedrooms === Number(bedrooms));

      // 4. Furnishing match
      const furnMatch = furnishing === 'Any' || p.furnishing === furnishing;

      // 5. Verified only match
      const verifiedMatch = !verifiedOnly || Boolean(p.verified);

      // 6. Query keyword search
      const q = query.trim().toLowerCase();
      const textMatch =
        !q ||
        p.title.toLowerCase().includes(q) ||
        p.location.toLowerCase().includes(q) ||
        (p.pincode && p.pincode.toLowerCase().includes(q)) ||
        p.description?.toLowerCase().includes(q) ||
        (p.amenities || []).some((a) => a.toLowerCase().includes(q));

      return locMatch && budgetMatch && bedMatch && furnMatch && verifiedMatch && textMatch;
    });

    if (sort === 'Lowest rent') {
      list.sort((a, b) => a.rent - b.rent);
    } else if (sort === 'Highest rent') {
      list.sort((a, b) => b.rent - a.rent);
    } else if (sort === 'Commute time') {
      list.sort((a, b) => parseInt(a.commute || '99') - parseInt(b.commute || '99'));
    } else {
      list.sort((a, b) => (b.match || 0) - (a.match || 0));
    }

    return list;
  }, [amenityFilteredProperties, activeProperties, selectedArea, minBudget, maxBudget, bedrooms, furnishing, verifiedOnly, query, sort]);

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (selectedArea !== 'All Cities') count++;
    if (minBudget.trim() || maxBudget.trim()) count++;
    if (bedrooms !== 'Any') count++;
    if (furnishing !== 'Any') count++;
    if (selectedAmenities.length > 0) count++;
    if (verifiedOnly) count++;
    if (query.trim()) count++;
    return count;
  }, [selectedArea, minBudget, maxBudget, bedrooms, furnishing, selectedAmenities, verifiedOnly, query]);

  const resetFilters = () => {
    setQuery('');
    setSelectedArea('All Cities');
    setMinBudget('');
    setMaxBudget('');
    setBedrooms('Any');
    setFurnishing('Any');
    setSelectedAmenities([]);
    setAmenityFilteredProperties(null);
    setVerifiedOnly(false);
    setSort('Best match');
  };

  const handleOpenDetails = (id: string) => {
    navigateWithCurtains(`/properties/${id}`, 'Property Details');
  };

  if (!mounted) {
    return <DashboardExploreSkeleton />;
  }

  return (
    <div className="w-full max-w-7xl mx-auto space-y-6 select-none">
      {/* 1. Header & Quick Search Bar */}
      <div className="flex flex-col gap-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 mt-0.5">
              Explore verified direct-owner listings across India with zero brokerage.
            </p>
          </div>

          <div className="flex items-center gap-2 self-start sm:self-auto">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-semibold bg-zinc-100 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-200 border border-zinc-200 dark:border-zinc-700/60 tabular-nums">
              <span className="size-1.5 rounded-full bg-emerald-500" />
              {results.length} Available
            </span>

            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowFilters(!showFilters)}
              className="h-8 text-xs gap-1.5 border-zinc-200 dark:border-zinc-800 text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800/80 cursor-pointer shadow-2xs active:scale-[0.98] touch-manipulation"
            >
              <SlidersHorizontal size={13} />
              <span>Filters</span>
              {activeFilterCount > 0 && (
                <span className="size-4 rounded-full bg-zinc-900 dark:bg-white text-white dark:text-zinc-900 text-[10px] font-bold flex items-center justify-center ml-0.5 tabular-nums">
                  {activeFilterCount}
                </span>
              )}
            </Button>
          </div>
        </div>

        {/* Search & Sort Controls Row */}
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-3">
          {/* Search Input */}
          <div className="relative flex-1">
            <Search
              size={16}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-zinc-400 dark:text-zinc-500 pointer-events-none"
            />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by city, locality, landmark, or amenities (e.g. Bengaluru, Balcony, Furnished)..."
              className="w-full h-10 pl-9 pr-9 bg-white dark:bg-zinc-900 border border-zinc-200/90 dark:border-zinc-800 rounded-xl text-base sm:text-sm text-zinc-900 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-500 focus:outline-hidden focus:border-zinc-400 dark:focus:border-zinc-600 shadow-2xs transition-colors"
            />
            {query && (
              <button
                type="button"
                onClick={() => setQuery('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200 p-0.5 rounded cursor-pointer active:scale-95 touch-manipulation"
                aria-label="Clear search query"
              >
                <X size={14} />
              </button>
            )}
          </div>

          {/* Sort Selector */}
          <div className="flex items-center gap-2 shrink-0">
            <div className="relative">
              <select
                value={sort}
                onChange={(e) => setSort(e.target.value)}
                className="h-10 pl-3 pr-8 bg-white dark:bg-zinc-900 border border-zinc-200/90 dark:border-zinc-800 rounded-xl text-base sm:text-xs font-medium text-zinc-800 dark:text-zinc-200 focus:outline-hidden focus:border-zinc-400 dark:focus:border-zinc-600 shadow-2xs appearance-none cursor-pointer transition-colors touch-manipulation"
              >
                {SORT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    Sort: {opt.label}
                  </option>
                ))}
              </select>
              <ArrowUpDown
                size={13}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 dark:text-zinc-500 pointer-events-none"
              />
            </div>
          </div>
        </div>
      </div>

      {/* 2. Filter Options Panel */}
      {showFilters && (
        <div className="p-4 sm:p-5 rounded-xl bg-white dark:bg-zinc-900/60 border border-zinc-200/90 dark:border-zinc-800/80 shadow-2xs space-y-4 transition-all">
          {/* Locality Chips */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 flex items-center gap-1.5">
                <MapPin size={13} />
                <span>City / Area</span>
              </label>
              {selectedArea !== 'All Cities' && (
                <button
                  type="button"
                  onClick={() => setSelectedArea('All Cities')}
                  className="text-[11px] text-zinc-600 dark:text-zinc-400 hover:underline cursor-pointer font-medium"
                >
                  Clear City
                </button>
              )}
            </div>
            <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-1">
              {areaChips.map((area) => (
                <button
                  key={area}
                  type="button"
                  onClick={() => setSelectedArea(area)}
                  className={`text-xs px-3 py-1.5 rounded-xl font-medium transition-all cursor-pointer shrink-0 active:scale-[0.98] ${
                    selectedArea === area
                      ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900 shadow-2xs font-semibold'
                      : 'bg-zinc-100/80 hover:bg-zinc-200/70 text-zinc-700 dark:bg-zinc-800/80 dark:hover:bg-zinc-800 dark:text-zinc-300'
                  }`}
                >
                  {area}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 pt-2 border-t border-zinc-100 dark:border-zinc-800/80">
            {/* BHK Filter */}
            <div>
              <label className="block text-[11px] font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-2">
                Bedrooms (BHK)
              </label>
              <div className="flex items-center gap-1.5">
                {BHK_OPTIONS.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setBedrooms(opt)}
                    className={`flex-1 text-xs py-1.5 rounded-xl font-medium transition-all cursor-pointer text-center active:scale-[0.98] ${
                      bedrooms === opt
                        ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900 shadow-2xs font-semibold'
                        : 'bg-zinc-100/80 hover:bg-zinc-200/70 text-zinc-700 dark:bg-zinc-800/80 dark:hover:bg-zinc-800 dark:text-zinc-300'
                    }`}
                  >
                    {opt === 'Any' ? 'Any' : opt === '3+' ? '3+ BHK' : `${opt} BHK`}
                  </button>
                ))}
              </div>
            </div>

            {/* Furnishing Filter */}
            <div>
              <label className="block text-[11px] font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-2">
                Furnishing
              </label>
              <div className="flex items-center gap-1.5">
                {FURNISHING_OPTIONS.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setFurnishing(opt)}
                    className={`flex-1 text-xs py-1.5 px-2 rounded-xl font-medium transition-all cursor-pointer text-center truncate active:scale-[0.98] ${
                      furnishing === opt
                        ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900 shadow-2xs font-semibold'
                        : 'bg-zinc-100/80 hover:bg-zinc-200/70 text-zinc-700 dark:bg-zinc-800/80 dark:hover:bg-zinc-800 dark:text-zinc-300'
                    }`}
                    title={opt}
                  >
                    {opt === 'Any'
                      ? 'Any'
                      : opt === 'Fully furnished'
                      ? 'Furnished'
                      : opt === 'Semi-furnished'
                      ? 'Semi'
                      : 'Unfurnished'}
                  </button>
                ))}
              </div>
            </div>

            {/* Budget Range (Min to Max) */}
            <div>
              <label className="block text-[11px] font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-2">
                Set Budget (₹/mo)
              </label>
              <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
                <input
                  type="number"
                  min="0"
                  step="500"
                  value={minBudget}
                  onChange={(e) => setMinBudget(e.target.value)}
                  placeholder="Min ₹"
                  aria-label="Minimum monthly budget"
                  className="w-full h-9 px-3 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-900 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-500 focus:outline-hidden focus:border-zinc-400 dark:focus:border-zinc-600 tabular-nums"
                />
                <span className="text-[11px] font-medium text-zinc-400 dark:text-zinc-500">to</span>
                <input
                  type="number"
                  min="0"
                  step="500"
                  value={maxBudget}
                  onChange={(e) => setMaxBudget(e.target.value)}
                  placeholder="Max ₹"
                  aria-label="Maximum monthly budget"
                  className="w-full h-9 px-3 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-900 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-500 focus:outline-hidden focus:border-zinc-400 dark:focus:border-zinc-600 tabular-nums"
                />
              </div>
            </div>
          </div>

          {/* Amenities Filter */}
          <div className="pt-2 border-t border-zinc-100 dark:border-zinc-800/80">
            <div className="flex items-center justify-between mb-2">
              <label className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 flex items-center gap-2">
                <span>Amenities</span>
                {amenitiesLoading && (
                  <span className="text-[10px] font-medium normal-case tracking-normal text-zinc-400 dark:text-zinc-500">
                    Filtering...
                  </span>
                )}
              </label>
              {selectedAmenities.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSelectedAmenities([])}
                  className="text-[11px] text-zinc-600 dark:text-zinc-400 hover:underline cursor-pointer font-medium"
                >
                  Clear Amenities ({selectedAmenities.length})
                </button>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {AVAILABLE_AMENITIES.map((amenity) => {
                const isSelected = selectedAmenities.includes(amenity);
                return (
                  <button
                    key={amenity}
                    type="button"
                    onClick={() => toggleAmenity(amenity)}
                    className={`inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-xl font-medium transition-all cursor-pointer active:scale-[0.98] ${
                      isSelected
                        ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900 shadow-2xs font-semibold'
                        : 'bg-zinc-100/80 hover:bg-zinc-200/70 text-zinc-700 dark:bg-zinc-800/80 dark:hover:bg-zinc-800 dark:text-zinc-300'
                    }`}
                  >
                    {isSelected && <Check size={11} strokeWidth={2.5} />}
                    <span>{amenity}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Quick Verified Toggle & Reset Row */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-zinc-100 dark:border-zinc-800/80">
            <button
              type="button"
              onClick={() => setVerifiedOnly(!verifiedOnly)}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer border active:scale-[0.98] ${
                verifiedOnly
                  ? 'bg-zinc-900 text-white border-transparent dark:bg-white dark:text-zinc-900 shadow-2xs'
                  : 'bg-zinc-100/80 text-zinc-700 border-transparent hover:bg-zinc-200/70 dark:bg-zinc-800/80 dark:text-zinc-300'
              }`}
            >
              <ShieldCheck size={14} className={verifiedOnly ? 'text-emerald-400 dark:text-emerald-600' : 'text-zinc-500'} />
              <span>Verified Direct Owners Only</span>
              {verifiedOnly && <Check size={13} className="ml-0.5" />}
            </button>

            {activeFilterCount > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={resetFilters}
                className="h-8 text-xs text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white gap-1.5 cursor-pointer"
              >
                <RotateCcw size={13} />
                <span>Reset all filters</span>
              </Button>
            )}
          </div>
        </div>
      )}

      {/* 3. Property Cards Grid */}
      {results.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {results.map((p) => (
            <PropertyCard
              key={p.id}
              property={p}
              isSaved={saved.includes(p.id)}
              onToggleSave={toggleSave}
              onOpenDetails={handleOpenDetails}
            />
          ))}
        </div>
      ) : (
        /* Empty State */
        <div className="py-16 px-6 text-center rounded-xl bg-white dark:bg-zinc-900/60 border border-zinc-200/90 dark:border-zinc-800/80 shadow-2xs">
          <div className="size-14 mx-auto rounded-lg bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400 flex items-center justify-center mb-4">
            <Compass size={28} />
          </div>
          <h3 className="text-base sm:text-lg font-bold text-zinc-900 dark:text-white">
            No properties found
          </h3>
          <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 max-w-md mx-auto mt-1 mb-6">
            We couldn&apos;t find any rental listings matching your current filter settings. Try expanding your search area or increasing your budget range.
          </p>
          <Button
            onClick={resetFilters}
            className="h-9 text-xs px-4 rounded-lg bg-zinc-900 hover:bg-zinc-800 text-white dark:bg-white dark:hover:bg-zinc-100 dark:text-zinc-900 font-semibold gap-2 shadow-xs cursor-pointer active:scale-[0.98]"
          >
            <RotateCcw size={13} />
            <span>Reset All Filters</span>
          </Button>
        </div>
      )}
    </div>
  );
}

export function DashboardExploreSkeleton() {
  return (
    <div className="w-full max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col gap-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1.5">
            <Skeleton className="h-7 w-48 rounded-lg" />
            <Skeleton className="h-4 w-full max-w-72 rounded-md" />
          </div>
          <div className="flex items-center gap-2">
            <Skeleton className="h-7 w-24 rounded-md" />
            <Skeleton className="h-8 w-20 rounded-xl" />
          </div>
        </div>

        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-3">
          <Skeleton className="h-10 flex-1 rounded-xl" />
          <Skeleton className="h-10 w-full sm:w-36 rounded-xl shrink-0" />
        </div>
      </div>

      <div className="p-4 sm:p-5 rounded-xl bg-white dark:bg-zinc-900/60 border border-zinc-200/90 dark:border-zinc-800/80 shadow-2xs space-y-4">
        <div className="space-y-2">
          <Skeleton className="h-3.5 w-28 rounded" />
          <div className="flex gap-2 overflow-hidden">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-8 w-20 rounded-xl shrink-0" />
            ))}
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 pt-2 border-t border-zinc-100 dark:border-zinc-800/80">
          <div className="space-y-2">
            <Skeleton className="h-3.5 w-24 rounded" />
            <Skeleton className="h-8 w-full rounded-xl" />
          </div>
          <div className="space-y-2">
            <Skeleton className="h-3.5 w-24 rounded" />
            <Skeleton className="h-8 w-full rounded-xl" />
          </div>
          <div className="space-y-2">
            <Skeleton className="h-3.5 w-24 rounded" />
            <Skeleton className="h-8 w-full rounded-xl" />
          </div>
        </div>
      </div>

      <PropertyGridSkeleton count={6} />
    </div>
  );
}

export default function DashboardExplorePage() {
  return (
    <Suspense fallback={<DashboardExploreSkeleton />}>
      <DashboardExploreContent />
    </Suspense>
  );
}

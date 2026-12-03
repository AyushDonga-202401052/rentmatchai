'use client';

import React, { useMemo, useState } from 'react';
import {
  ArrowLeftRight,
  Compass,
  Check,
  MapPin,
  ChevronDown,
} from 'lucide-react';
import { useProperty } from '@/src/context/PropertyContext';
import { usePageCurtains } from '@/src/components/ui/page-curtains';
import { Button } from '@/src/components/ui/button';

const money = (n: number) => '₹' + Number(n).toLocaleString('en-IN');

export default function ComparePropertiesPage() {
  const { properties, saved, openEnquiry } = useProperty();
  const { navigateWithCurtains } = usePageCurtains();

  const savedProperties = useMemo(
    () => properties.filter((p) => saved.includes(p.id)),
    [properties, saved],
  );

  const [leftId, setLeftId] = useState<string>('');
  const [rightId, setRightId] = useState<string>('');

  const resolvedLeftId = useMemo(() => {
    if (savedProperties.some((p) => p.id === leftId)) return leftId;
    return savedProperties[0]?.id || '';
  }, [savedProperties, leftId]);

  const resolvedRightId = useMemo(() => {
    if (savedProperties.some((p) => p.id === rightId) && rightId !== resolvedLeftId) {
      return rightId;
    }
    return savedProperties.find((p) => p.id !== resolvedLeftId)?.id || '';
  }, [savedProperties, rightId, resolvedLeftId]);

  const leftProperty = useMemo(
    () => savedProperties.find((p) => p.id === resolvedLeftId) || null,
    [savedProperties, resolvedLeftId],
  );

  const rightProperty = useMemo(
    () => savedProperties.find((p) => p.id === resolvedRightId) || null,
    [savedProperties, resolvedRightId],
  );

  const comparedPair = [leftProperty, rightProperty];

  const handleSelectLeft = (nextId: string) => {
    if (nextId === resolvedRightId) {
      setRightId(resolvedLeftId);
    }
    setLeftId(nextId);
  };

  const handleSelectRight = (nextId: string) => {
    if (nextId === resolvedLeftId) {
      setLeftId(resolvedRightId);
    }
    setRightId(nextId);
  };

  const handleOpenDetails = (id: string) => {
    navigateWithCurtains(`/properties/${id}`, 'Property Details');
  };

  if (savedProperties.length < 2) {
    return (
      <div className="w-full max-w-7xl mx-auto py-20 px-4 text-center">
        <div className="size-16 mx-auto rounded-xl bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300 flex items-center justify-center mb-4 border border-zinc-200 dark:border-zinc-700/60 shadow-2xs">
          <ArrowLeftRight size={28} />
        </div>
        <h2 className="text-xl sm:text-2xl font-black tracking-tight text-zinc-950 dark:text-white">
          Compare Verified Homes
        </h2>
        <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 max-w-md mx-auto mt-1 mb-6 leading-relaxed">
          Shortlist at least 2 rental properties to compare pricing, deposits, layout, and amenities side-by-side.
        </p>
        <Button
          onClick={() => navigateWithCurtains('/dashboard/explore', 'Find Properties')}
          className="h-10 text-xs px-6 rounded-lg bg-zinc-950 hover:bg-zinc-850 text-white dark:bg-white dark:hover:bg-zinc-150 dark:text-zinc-950 font-bold gap-2 shadow-xs cursor-pointer active:scale-95 transition-all"
        >
          <Compass size={15} />
          <span>Browse Available Homes</span>
        </Button>
      </div>
    );
  }

  const allAmenities = Array.from(
    new Set(
      comparedPair
        .filter((p): p is NonNullable<typeof p> => Boolean(p))
        .flatMap((p) => p.amenities || []),
    ),
  );

  return (
    <div className="w-full max-w-7xl mx-auto space-y-6 select-none">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black tracking-tight text-zinc-950 dark:text-white">
            Compare Properties
          </h1>
          <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400">
            Select two shortlisted properties to compare specs, pricing, and amenities side-by-side
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigateWithCurtains('/dashboard/shortlist', 'My Shortlist')}
            className="text-xs rounded-lg border-zinc-200 dark:border-zinc-800 text-zinc-700 dark:text-zinc-300 cursor-pointer active:scale-95"
          >
            <span>Shortlist ({saved.length})</span>
          </Button>
        </div>
      </div>

      {/* Side-by-Side Comparison Table with Property Selectors on Top (No Photos) */}
      <div className="overflow-x-auto rounded-xl border border-zinc-200/90 dark:border-zinc-800/90 bg-white dark:bg-zinc-900/60 shadow-2xs">
        <table className="w-full text-left border-collapse min-w-[600px]">
          <thead>
            <tr className="border-b border-zinc-200/90 dark:border-zinc-800/90 bg-zinc-50/70 dark:bg-zinc-900/40">
              <th className="py-4 px-5 sm:px-6 w-44 sm:w-52 text-xs font-semibold text-zinc-500 dark:text-zinc-400 align-top">
                Specification
              </th>

              {[
                {
                  slotLabel: 'Property 1',
                  value: resolvedLeftId,
                  otherValue: resolvedRightId,
                  onChange: handleSelectLeft,
                  selected: leftProperty,
                },
                {
                  slotLabel: 'Property 2',
                  value: resolvedRightId,
                  otherValue: resolvedLeftId,
                  onChange: handleSelectRight,
                  selected: rightProperty,
                },
              ].map((slot) => (
                <th key={slot.slotLabel} className="py-4 px-5 sm:px-6 w-1/2 min-w-[220px] align-top">
                  <div className="space-y-2.5">
                    <label className="block text-[10px] font-bold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
                      {slot.slotLabel}
                    </label>
                    <div className="relative">
                      <select
                        aria-label={`Select ${slot.slotLabel}`}
                        value={slot.value}
                        onChange={(e) => slot.onChange(e.target.value)}
                        className="w-full h-10 pl-3 pr-9 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-950 text-xs font-semibold text-zinc-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-ring appearance-none cursor-pointer"
                      >
                        {savedProperties.map((option) => (
                          <option
                            key={option.id}
                            value={option.id}
                            disabled={option.id === slot.otherValue}
                          >
                            {option.title} ({money(option.rent)}/mo)
                            {option.id === slot.otherValue ? ' — Already selected' : ''}
                          </option>
                        ))}
                      </select>
                      <ChevronDown
                        size={14}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 pointer-events-none"
                      />
                    </div>

                    {slot.selected && (
                      <div className="pt-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-zinc-100 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-200 border border-zinc-200 dark:border-zinc-700/60">
                            {slot.selected.match ? `${slot.selected.match}% Match` : slot.selected.propertyType}
                          </span>
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20">
                            {slot.selected.status === 'ACTIVE' ? 'Available' : 'Paused'}
                          </span>
                        </div>
                        <p className="text-sm font-bold text-zinc-950 dark:text-white truncate">
                          {slot.selected.title}
                        </p>
                        <p className="text-[11px] font-normal text-zinc-500 dark:text-zinc-400 flex items-center gap-1 truncate">
                          <MapPin size={11} className="shrink-0" />
                          <span className="truncate">
                            {[slot.selected.location, slot.selected.pincode].filter(Boolean).join(' · ')}
                          </span>
                        </p>
                      </div>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>

          <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80 text-xs">
            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Property Type</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 font-medium text-zinc-900 dark:text-zinc-100">
                  {p?.propertyType || '—'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Monthly Rent</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 font-bold text-zinc-950 dark:text-white tabular-nums">
                  {p ? `${money(p.rent)}/mo` : '—'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Security Deposit</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 text-zinc-700 dark:text-zinc-300 tabular-nums">
                  {p ? money(p.deposit) : '—'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Layout</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 text-zinc-700 dark:text-zinc-300">
                  {p ? `${p.bedrooms} BHK · ${p.bathrooms} Bath` : '—'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Carpet Area</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 text-zinc-700 dark:text-zinc-300 tabular-nums">
                  {p?.sqft ? `${p.sqft} sq ft` : '—'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Furnishing</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 text-zinc-700 dark:text-zinc-300 font-medium">
                  {p?.furnishing || '—'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Availability</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 text-zinc-700 dark:text-zinc-300">
                  {p?.availableFrom || 'Available now'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Transit &amp; Commute</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6 text-zinc-700 dark:text-zinc-300">
                  {p?.commute || 'Convenient commute'}
                </td>
              ))}
            </tr>

            <tr>
              <td className="py-3.5 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Direct Owner</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-3.5 px-5 sm:px-6">
                  {p ? (
                    <span className="inline-flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400 font-semibold">
                      <Check size={14} strokeWidth={2.5} />
                      <span>{p.listerName}</span>
                    </span>
                  ) : '—'}
                </td>
              ))}
            </tr>

            {allAmenities.slice(0, 8).map((amenity) => (
              <tr key={amenity}>
                <td className="py-3 px-5 sm:px-6 text-zinc-500 dark:text-zinc-400">{amenity}</td>
                {comparedPair.map((p, idx) => {
                  const hasAmenity = Boolean(p?.amenities?.includes(amenity));
                  return (
                    <td key={p?.id || idx} className="py-3 px-5 sm:px-6">
                      {hasAmenity ? (
                        <Check size={15} className="text-zinc-950 dark:text-white" strokeWidth={2.5} />
                      ) : (
                        <span className="text-zinc-300 dark:text-zinc-700">—</span>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}

            <tr className="bg-zinc-50/50 dark:bg-zinc-900/30">
              <td className="py-4 px-5 sm:px-6 font-medium text-zinc-500 dark:text-zinc-400">Actions</td>
              {comparedPair.map((p, idx) => (
                <td key={p?.id || idx} className="py-4 px-5 sm:px-6">
                  {p && (
                    <div className="flex flex-col sm:flex-row gap-2">
                      <Button
                        size="sm"
                        onClick={() => handleOpenDetails(p.id)}
                        className="flex-1 text-xs h-8.5 rounded-lg bg-zinc-950 hover:bg-zinc-850 text-white dark:bg-white dark:hover:bg-zinc-150 dark:text-zinc-950 cursor-pointer font-bold active:scale-95 shadow-2xs"
                      >
                        View Details
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => openEnquiry(p)}
                        className="flex-1 text-xs h-8.5 rounded-lg border-zinc-200 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200 cursor-pointer active:scale-95"
                      >
                        Contact Owner
                      </Button>
                    </div>
                  )}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}

import type { Property } from '../constants/initialData';

/**
 * Normalize a landlord phone number into international WhatsApp digits (defaults 10-digit Indian numbers to +91).
 */
export function formatWhatsAppPhone(phone?: string | null, minDigits = 7): string | null {
  if (!phone) return null;
  const digits = phone.replace(/\D/g, '');
  if (digits.length < minDigits) return null;
  if (digits.length === 10) return `91${digits}`;
  if (digits.length === 11 && digits.startsWith('0')) return `91${digits.slice(1)}`;
  return digits;
}

/**
 * Build a pre-filled WhatsApp click-to-chat URL targeting the property owner's phone number.
 */
export function buildLandlordWhatsAppUrl(property: Property): string | null {
  const digits = formatWhatsAppPhone(property.listerPhone);
  if (!digits) return null;

  const formattedRent = `₹${Number(property.rent || 0).toLocaleString('en-IN')}/mo`;
  const locationPart = property.location ? ` in ${property.location}` : '';
  const ownerGreeting = property.listerName ? `Hi ${property.listerName}` : 'Hi';

  const message = `${ownerGreeting}, I found your property "${property.title}"${locationPart} (${formattedRent}) on RentMatchAI. I'm interested in scheduling a visit — is it still available?`;

  return `https://wa.me/${digits}?text=${encodeURIComponent(message)}`;
}

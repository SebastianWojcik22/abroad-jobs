import 'server-only';
import Stripe from 'stripe';
import { createClient as createAdmin } from '@supabase/supabase-js';

/** Stripe aktywny tylko, gdy w Vercelu są klucze. Bez nich strona pokazuje "płatności wkrótce". */
export function stripeConfigured() {
  return Boolean(process.env.STRIPE_SECRET_KEY && process.env.STRIPE_PRICE_ID);
}

export function stripe() {
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) throw new Error('Brak STRIPE_SECRET_KEY');
  return new Stripe(key);
}

export const PRICE_LABEL = process.env.NEXT_PUBLIC_PRICE_LABEL ?? '39 zł / miesiąc';

/** Klient z kluczem serwisowym – TYLKO po stronie serwera (webhook). Omija RLS. */
export function supabaseAdmin() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) throw new Error('Brak SUPABASE_SERVICE_ROLE_KEY');
  return createAdmin(url, key, { auth: { persistSession: false } });
}

export function siteUrl() {
  return (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://abroad-jobs.vercel.app').replace(/\/$/, '');
}

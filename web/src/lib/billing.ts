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

export const PRICE_LABEL = process.env.NEXT_PUBLIC_PRICE_LABEL ?? '59 zł/mies.';

/** Klient z kluczem serwisowym – TYLKO po stronie serwera (webhook). Omija RLS. */
export function supabaseAdmin() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) throw new Error('Brak SUPABASE_SERVICE_ROLE_KEY');
  return createAdmin(url, key, { auth: { persistSession: false } });
}

export function siteUrl() {
  return (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://getbetterjob.eu').replace(/\/$/, '');
}

const STATUS: Record<string, string> = {
  active: 'active',
  trialing: 'trialing',
  past_due: 'past_due',
  canceled: 'canceled',
  unpaid: 'inactive',
  incomplete: 'inactive',
  incomplete_expired: 'inactive',
  paused: 'inactive',
};

/** Zapisuje/aktualizuje subskrybenta (po mailu) na podstawie subskrypcji Stripe. */
export async function upsertFromSubscription(sub: Stripe.Subscription, email?: string | null) {
  const db = supabaseAdmin();
  let mail = email?.toLowerCase() ?? null;
  const customerId = typeof sub.customer === 'string' ? sub.customer : sub.customer.id;
  if (!mail) {
    const cust = await stripe().customers.retrieve(customerId);
    mail = !cust.deleted && cust.email ? cust.email.toLowerCase() : null;
  }
  if (!mail) return;
  const periodEnd = sub.items.data[0]?.current_period_end;
  await db.from('subscribers').upsert(
    {
      email: mail,
      status: STATUS[sub.status] ?? 'inactive',
      stripe_customer_id: customerId,
      stripe_subscription_id: sub.id,
      current_period_end: periodEnd ? new Date(periodEnd * 1000).toISOString() : null,
    },
    { onConflict: 'email' },
  );
}

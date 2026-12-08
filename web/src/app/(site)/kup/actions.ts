'use server';
import { redirect } from 'next/navigation';
import { siteUrl, stripe, stripeConfigured } from '@/lib/billing';
import { createClient } from '@/lib/supabase/server';

/** Tworzy sesję Stripe Checkout (subskrypcja) dla zalogowanego maila i przekierowuje do płatności. */
export async function startCheckout() {
  if (!stripeConfigured()) redirect('/kup?soon=1');
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user?.email) redirect('/login?next=/kup');
  const session = await stripe().checkout.sessions.create({
    mode: 'subscription',
    line_items: [{ price: process.env.STRIPE_PRICE_ID!, quantity: 1 }],
    customer_email: user.email.toLowerCase(),
    client_reference_id: user.id,
    allow_promotion_codes: true,
    success_url: `${siteUrl()}/premium?welcome=1`,
    cancel_url: `${siteUrl()}/kup`,
    locale: 'pl',
  });
  redirect(session.url!);
}

/** Portal klienta Stripe: zmiana karty, anulowanie. */
export async function openBillingPortal() {
  if (!stripeConfigured()) redirect('/premium');
  const supabase = await createClient();
  const { data: sub } = await supabase.from('subscribers').select('stripe_customer_id').maybeSingle();
  if (!sub?.stripe_customer_id) redirect('/kup');
  const portal = await stripe().billingPortal.sessions.create({
    customer: sub.stripe_customer_id,
    return_url: `${siteUrl()}/premium`,
  });
  redirect(portal.url);
}

import { NextResponse, type NextRequest } from 'next/server';
import type Stripe from 'stripe';
import { stripe, supabaseAdmin, upsertFromSubscription } from '@/lib/billing';
import { createClient } from '@/lib/supabase/server';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

/** Ile po zakupie link powrotny ze Stripe może zalogować (potem: logowanie kodem z maila). */
const CLAIM_WINDOW_MS = 2 * 60 * 60 * 1000;
const CLAIMED_KEY = 'gbj_login_claimed';

/**
 * Powrót ze Stripe po płatności: odblokowuje dostęp i loguje kupującego BEZ maila z kodem.
 * Bezpieczeństwo: sesja musi być opłacona, świeża (2 h) i użyta tylko raz
 * (znacznik w metadata subskrypcji) – inaczej odsyłamy do zwykłego logowania.
 */
export async function GET(request: NextRequest) {
  const { searchParams, origin } = request.nextUrl;
  const sessionId = searchParams.get('session_id');
  const toLogin = (email?: string | null) =>
    NextResponse.redirect(
      `${origin}/login?next=${encodeURIComponent('/premium')}${email ? `&email=${encodeURIComponent(email)}` : ''}`,
    );
  if (!sessionId || !sessionId.startsWith('cs_')) return NextResponse.redirect(`${origin}/kup`);

  let session: Stripe.Checkout.Session;
  try {
    session = await stripe().checkout.sessions.retrieve(sessionId, { expand: ['subscription'] });
  } catch {
    return NextResponse.redirect(`${origin}/kup`);
  }
  const email = (session.customer_details?.email ?? session.customer_email ?? '').toLowerCase() || null;
  const sub = session.subscription as Stripe.Subscription | null;
  if (session.status !== 'complete' || session.mode !== 'subscription' || !sub || typeof sub === 'string' || !email) {
    return NextResponse.redirect(`${origin}/kup`);
  }

  // Dostęp zapisujemy od razu – nie czekamy na webhook.
  await upsertFromSubscription(sub, email);

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (user?.email?.toLowerCase() === email) return NextResponse.redirect(`${origin}/premium?welcome=1`);

  const fresh = session.created * 1000 > Date.now() - CLAIM_WINDOW_MS;
  if (!fresh || sub.metadata?.[CLAIMED_KEY]) return toLogin(email);

  // Jednorazowo: oznacz, potem zaloguj (link generowany po stronie serwera, bez wysyłania maila).
  await stripe().subscriptions.update(sub.id, { metadata: { ...sub.metadata, [CLAIMED_KEY]: new Date().toISOString() } });
  const { data, error } = await supabaseAdmin().auth.admin.generateLink({ type: 'magiclink', email });
  if (error || !data.properties?.hashed_token) return toLogin(email);
  const { error: otpError } = await supabase.auth.verifyOtp({ type: 'email', token_hash: data.properties.hashed_token });
  if (otpError) return toLogin(email);
  return NextResponse.redirect(`${origin}/premium?welcome=1`);
}

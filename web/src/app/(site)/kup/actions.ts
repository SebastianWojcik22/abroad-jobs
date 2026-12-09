"use server";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { siteUrl, stripe, stripeConfigured } from "@/lib/billing";
import { createClient } from "@/lib/supabase/server";

/** Adres, z którego klient przyszedł (getbetterjob.eu / vercel.app), żeby po płatności wrócił na tę samą domenę (ciasteczka sesji). */
async function originUrl() {
  const h = await headers();
  const host = h.get("x-forwarded-host") ?? h.get("host");
  if (!host) return siteUrl();
  const proto =
    h.get("x-forwarded-proto") ??
    (host.startsWith("localhost") ? "http" : "https");
  return `${proto}://${host}`;
}

/**
 * Sesja Stripe Checkout (subskrypcja) – BEZ wcześniejszego logowania.
 * Mail klient podaje w Stripe; po płatności /kup/gotowe loguje go automatycznie.
 * Zalogowanemu podstawiamy jego mail.
 */
export async function startCheckout() {
  if (!stripeConfigured()) redirect("/kup?soon=1");
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const origin = await originUrl();
  const session = await stripe().checkout.sessions.create({
    mode: "subscription",
    line_items: [{ price: process.env.STRIPE_PRICE_ID!, quantity: 1 }],
    ...(user?.email
      ? {
          customer_email: user.email.toLowerCase(),
          client_reference_id: user.id,
        }
      : {}),
    allow_promotion_codes: true,
    success_url: `${origin}/kup/gotowe?session_id={CHECKOUT_SESSION_ID}`,
    cancel_url: `${origin}/kup`,
    locale: "pl",
    // Zgoda na regulamin + żądanie natychmiastowego dostępu (treść cyfrowa, art. 38 pkt 13 u.p.k.).
    // Wymaga adresu regulaminu w Stripe → Settings → Public details (ustawiony: getbetterjob.eu/regulamin).
    consent_collection: { terms_of_service: "required" },
    custom_text: {
      terms_of_service_acceptance: {
        message: `Akceptuję [regulamin](${origin}/regulamin) i chcę dostęp od razu. Wiem, że tracę wtedy 14-dniowe prawo odstąpienia od umowy – gwarancja zwrotu w ciągu 7 dni nadal obowiązuje.`,
      },
    },
  });
  redirect(session.url!);
}

/** Portal klienta Stripe: zmiana karty, anulowanie. */
export async function openBillingPortal() {
  if (!stripeConfigured()) redirect("/premium");
  const supabase = await createClient();
  const { data: sub } = await supabase
    .from("subscribers")
    .select("stripe_customer_id")
    .maybeSingle();
  if (!sub?.stripe_customer_id) redirect("/kup");
  const portal = await stripe().billingPortal.sessions.create({
    customer: sub.stripe_customer_id,
    return_url: `${await originUrl()}/premium`,
  });
  redirect(portal.url);
}

import { NextResponse, type NextRequest } from 'next/server';
import type Stripe from 'stripe';
import { stripe, supabaseAdmin } from '@/lib/billing';

export const runtime = 'nodejs';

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

async function upsertFromSubscription(sub: Stripe.Subscription, email?: string | null) {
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

/** Webhook Stripe: aktywuje/wygasza dostęp. Podpis weryfikowany STRIPE_WEBHOOK_SECRET. */
export async function POST(request: NextRequest) {
  const secret = process.env.STRIPE_WEBHOOK_SECRET;
  const sig = request.headers.get('stripe-signature');
  if (!secret || !sig) return NextResponse.json({ error: 'not configured' }, { status: 400 });
  let event: Stripe.Event;
  try {
    event = stripe().webhooks.constructEvent(await request.text(), sig, secret);
  } catch {
    return NextResponse.json({ error: 'bad signature' }, { status: 400 });
  }
  switch (event.type) {
    case 'checkout.session.completed': {
      const s = event.data.object;
      if (s.mode === 'subscription' && s.subscription) {
        const sub = await stripe().subscriptions.retrieve(String(s.subscription));
        await upsertFromSubscription(sub, s.customer_details?.email ?? s.customer_email);
      }
      break;
    }
    case 'customer.subscription.updated':
    case 'customer.subscription.deleted':
      // Pobieramy subskrypcję przez SDK, żeby kształt danych nie zależał od wersji API webhooka.
      await upsertFromSubscription(await stripe().subscriptions.retrieve(event.data.object.id));
      break;
  }
  return NextResponse.json({ received: true });
}

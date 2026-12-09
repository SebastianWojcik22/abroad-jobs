import { NextResponse, type NextRequest } from 'next/server';
import type Stripe from 'stripe';
import { stripe, upsertFromSubscription } from '@/lib/billing';

export const runtime = 'nodejs';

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

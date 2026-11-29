'use server';
import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { createClient } from '@/lib/supabase/server';

import { CHANNELS, STATUSES } from '@/lib/crm';

const str = (f: FormData, k: string) => {
  const v = String(f.get(k) ?? '').trim();
  return v || null;
};
const url = (v: string | null) => (v && !/^https?:\/\//i.test(v) ? `https://${v}` : v);
const countries = (v: string | null) =>
  (v ?? '')
    .toUpperCase()
    .split(/[\s,;]+/)
    .filter((c) => /^[A-Z]{2}$/.test(c));

function agencyFields(f: FormData) {
  return {
    name: str(f, 'name'),
    phone: str(f, 'phone'),
    email: str(f, 'email')?.toLowerCase() ?? null,
    website_url: url(str(f, 'website_url')),
    offers_url: url(str(f, 'offers_url')),
    city: str(f, 'city'),
    target_countries: countries(str(f, 'target_countries')),
  };
}

export async function createAgency(f: FormData) {
  const data = agencyFields(f);
  if (!data.name) throw new Error('Podaj nazwę');
  const supabase = await createClient();
  const { data: row, error } = await supabase
    .from('agencies')
    .insert({ ...data, contact_preference: 'phone' })
    .select('id')
    .single();
  if (error) throw new Error(error.message);
  revalidatePath('/crm');
  redirect(`/crm/${row.id}`);
}

export async function updateAgency(f: FormData) {
  const id = str(f, 'id');
  const data = agencyFields(f);
  if (!id || !data.name) throw new Error('Brak danych');
  const supabase = await createClient();
  const { error } = await supabase.from('agencies').update(data).eq('id', id);
  if (error) throw new Error(error.message);
  revalidatePath(`/crm/${id}`);
  revalidatePath('/crm');
}

/** Notatka po rozmowie: wpis w outreach + aktualizacja statusu i przypomnienia agencji. */
export async function logContact(f: FormData) {
  const id = str(f, 'id');
  const summary = str(f, 'summary');
  const channel = (str(f, 'channel') ?? 'phone') as (typeof CHANNELS)[number];
  const status = str(f, 'status') as (typeof STATUSES)[number] | null;
  const reminder = str(f, 'reminder');
  if (!id || !summary || !CHANNELS.includes(channel)) throw new Error('Uzupełnij notatkę');
  if (status && !STATUSES.includes(status)) throw new Error('Zły status');
  const reminderAt = reminder ? new Date(`${reminder}T09:00:00`).toISOString() : null;

  const supabase = await createClient();
  const { error: e1 } = await supabase.from('outreach').insert({
    agency_id: id,
    channel,
    direction: 'outbound',
    summary,
    next_step: str(f, 'next_step'),
    reminder_at: reminderAt,
  });
  if (e1) throw new Error(e1.message);
  const { error: e2 } = await supabase
    .from('agencies')
    .update({
      last_contacted_at: new Date().toISOString(),
      next_followup_at: reminderAt,
      ...(status ? { partnership_status: status } : {}),
    })
    .eq('id', id);
  if (e2) throw new Error(e2.message);
  revalidatePath(`/crm/${id}`);
  revalidatePath('/crm');
}

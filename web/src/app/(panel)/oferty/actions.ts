'use server';
import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { createClient } from '@/lib/supabase/server';
import type { ReviewStatus } from '@/lib/jobs';

const ALLOWED: ReviewStatus[] = ['pending', 'approved', 'rejected'];

/** Zmiana statusu oferty. Uprawnienia egzekwuje RLS (tylko owner/editor może zapisać). */
export async function setReviewStatus(formData: FormData) {
  const id = String(formData.get('id') ?? '');
  const status = String(formData.get('status') ?? '') as ReviewStatus;
  if (!id || !ALLOWED.includes(status)) throw new Error('Nieprawidłowe dane');
  const supabase = await createClient();
  if (status === 'approved') {
    // zasada: zatwierdzamy tylko oferty ze stawką z ogłoszenia
    const { data: job } = await supabase.from('jobs').select('salary_min').eq('id', id).maybeSingle();
    if (!job || job.salary_min == null) throw new Error('Brak stawki w ogłoszeniu – nie można zatwierdzić');
  }
  // review_manual: decyzja człowieka, automatyczna kontrola jej nie zmienia
  const { error } = await supabase
    .from('jobs')
    .update({
      review_status: status,
      reviewed_at: status === 'pending' ? null : new Date().toISOString(),
      review_manual: true,
    })
    .eq('id', id);
  if (error) throw new Error(error.message);
  // Bez revalidatePath('/oferty'): lista jest dynamiczna, a przerysowanie 100 kart po każdym kliknięciu zamulało panel.
  // Karta znika po stronie klienta; strona oferty odświeża się sama (router.refresh).
}

const CURRENCIES = ['EUR', 'CHF', 'NOK', 'SEK', 'DKK', 'ISK', 'GBP', 'PLN'] as const;
const PERIODS = ['hour', 'day', 'week', 'month', 'year'] as const;
const SAL_TYPES = ['gross', 'net', 'unknown'] as const;
const ACCOMMODATION = ['included', 'paid', 'not_included', 'unknown'] as const;

const field = (f: FormData, k: string) => {
  const v = String(f.get(k) ?? '').trim();
  return v || null;
};
const amount = (v: string | null) => {
  if (!v) return null;
  const n = Number(v.replace(/\s/g, '').replace(',', '.'));
  return Number.isFinite(n) && n > 0 ? n : null;
};
const oneOf = <T extends string>(v: string | null, list: readonly T[], fallback: T | null = null) =>
  v && (list as readonly string[]).includes(v) ? (v as T) : fallback;

/** Ręcznie dodana, sprawdzona oferta (np. z grupy). Stawka tylko taka, jak w oryginale; link do oryginału wymagany. */
export async function createManualJob(f: FormData) {
  const title = field(f, 'title');
  const country = field(f, 'country')?.toUpperCase() ?? null;
  const jobUrl = field(f, 'job_url');
  if (!title || !country || !/^[A-Z]{2}$/.test(country) || !jobUrl || !/^https?:\/\//i.test(jobUrl)) {
    throw new Error('Podaj tytuł, kraj i link do oryginału (https://…)');
  }
  const min = amount(field(f, 'salary_min'));
  const max = amount(field(f, 'salary_max'));
  const currency = oneOf(field(f, 'salary_currency'), CURRENCIES);
  const period = oneOf(field(f, 'salary_period'), PERIODS);
  const hasSalary = min != null && currency != null && period != null;
  const approve = f.get('approve') === 'on';

  const supabase = await createClient();
  const { data: src, error: e1 } = await supabase.from('sources').select('id').eq('slug', 'manual').single();
  if (e1 || !src) throw new Error('Brak źródła "manual" – uruchom migrację');
  const { data: row, error } = await supabase
    .from('jobs')
    .insert({
      dedup_hash: `manual:${crypto.randomUUID()}`,
      primary_source_id: src.id,
      title,
      country,
      city: field(f, 'city'),
      employer_name: field(f, 'employer_name') ?? 'Pracodawca (do uzupełnienia)',
      description: field(f, 'description'),
      salary_min: hasSalary ? min : null,
      salary_max: hasSalary && max != null && max >= min ? max : null,
      salary_currency: hasSalary ? currency : null,
      salary_period: hasSalary ? period : null,
      salary_type: hasSalary ? oneOf(field(f, 'salary_type'), SAL_TYPES, 'unknown') : null,
      salary_raw_text: hasSalary ? field(f, 'salary_raw') : null,
      accommodation: oneOf(field(f, 'accommodation'), ACCOMMODATION, 'unknown'),
      job_url: jobUrl,
      apply_url: field(f, 'apply_url') ?? jobUrl,
      published_at: new Date().toISOString(),
      last_verified_at: new Date().toISOString(),
      review_status: approve ? 'approved' : 'pending',
      reviewed_at: approve ? new Date().toISOString() : null,
    })
    .select('id')
    .single();
  if (error) throw new Error(error.message);
  revalidatePath('/oferty');
  redirect(`/oferty/${row.id}`);
}

'use server';
import { revalidatePath } from 'next/cache';
import { createClient } from '@/lib/supabase/server';
import type { ReviewStatus } from '@/lib/jobs';

const ALLOWED: ReviewStatus[] = ['pending', 'approved', 'rejected'];

/** Zmiana statusu oferty. Uprawnienia egzekwuje RLS (tylko owner/editor może zapisać). */
export async function setReviewStatus(formData: FormData) {
  const id = String(formData.get('id') ?? '');
  const status = String(formData.get('status') ?? '') as ReviewStatus;
  if (!id || !ALLOWED.includes(status)) throw new Error('Nieprawidłowe dane');
  const supabase = await createClient();
  const { error } = await supabase
    .from('jobs')
    .update({ review_status: status, reviewed_at: status === 'pending' ? null : new Date().toISOString() })
    .eq('id', id);
  if (error) throw new Error(error.message);
  revalidatePath('/oferty');
  revalidatePath(`/oferty/${id}`);
}

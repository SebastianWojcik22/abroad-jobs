'use server';
import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { createClient, getSessionWithRole } from '@/lib/supabase/server';

export async function toggleSource(f: FormData) {
  const id = String(f.get('id') ?? '');
  const enabled = f.get('enabled') === 'true';
  if (!id) throw new Error('Brak źródła');
  const supabase = await createClient();
  const { error } = await supabase.from('sources').update({ is_enabled: enabled }).eq('id', id);
  if (error) throw new Error(error.message);
  revalidatePath('/zrodla');
}

/**
 * Uruchamia workflow "Zadania dzienne" (krok ingest) przez GitHub API.
 * Wymaga w Vercelu: GITHUB_DISPATCH_TOKEN (fine-grained PAT: Actions read/write dla repo) i GITHUB_REPO.
 */
export async function fetchNow() {
  const { role } = await getSessionWithRole();
  if (role !== 'owner' && role !== 'editor') redirect('/zrodla?msg=forbidden');
  const token = process.env.GITHUB_DISPATCH_TOKEN;
  const repo = process.env.GITHUB_REPO ?? 'SebastianWojcik22/abroad-jobs';
  if (!token) redirect('/zrodla?msg=no-token');
  const res = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/daily.yml/dispatches`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
    },
    body: JSON.stringify({ ref: 'main', inputs: { step: 'ingest' } }),
    cache: 'no-store',
  });
  redirect(res.ok ? '/zrodla?msg=started' : `/zrodla?msg=error&code=${res.status}`);
}

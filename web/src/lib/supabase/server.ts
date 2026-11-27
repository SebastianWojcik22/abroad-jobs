import { createServerClient } from '@supabase/ssr';
import { cookies } from 'next/headers';
import { supabaseEnv } from '@/lib/env';

export async function createClient() {
  const cookieStore = await cookies();
  const { url, key } = supabaseEnv();
  return createServerClient(url, key, {
    cookies: {
      getAll: () => cookieStore.getAll(),
      setAll: (toSet) => {
        try {
          toSet.forEach(({ name, value, options }) => cookieStore.set(name, value, options));
        } catch {
          // Wywołane z Server Component – sesję odświeża proxy.ts.
        }
      },
    },
  });
}

export type Role = 'owner' | 'editor' | 'viewer';

/** Zalogowany użytkownik + rola z allowlisty (app_users). role=null => brak dostępu. */
export async function getSessionWithRole() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) return { supabase, user: null, role: null as Role | null };
  const { data: role } = await supabase.rpc('app_role');
  return { supabase, user, role: (role as Role | null) ?? null };
}

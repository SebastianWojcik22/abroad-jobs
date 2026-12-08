import { NextResponse, type NextRequest } from 'next/server';
import { getSessionWithRole } from '@/lib/supabase/server';

/** Po zalogowaniu: zespół -> panel, pozostali -> strefa subskrybenta (lub ?next). */
export async function GET(request: NextRequest) {
  const { origin, searchParams } = request.nextUrl;
  const next = searchParams.get('next');
  const { user, role } = await getSessionWithRole();
  if (!user) return NextResponse.redirect(`${origin}/login`);
  if (next && next.startsWith('/') && !next.startsWith('//')) return NextResponse.redirect(`${origin}${next}`);
  return NextResponse.redirect(`${origin}${role ? '/oferty' : '/premium'}`);
}

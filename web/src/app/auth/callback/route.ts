import { NextResponse, type NextRequest } from 'next/server';
import { createClient } from '@/lib/supabase/server';

export async function GET(request: NextRequest) {
  const { searchParams, origin } = request.nextUrl;
  const code = searchParams.get('code');
  if (code) {
    const supabase = await createClient();
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    const next = searchParams.get('next');
    if (!error) return NextResponse.redirect(`${origin}/start${next ? `?next=${encodeURIComponent(next)}` : ''}`);
  }
  return NextResponse.redirect(`${origin}/login`);
}

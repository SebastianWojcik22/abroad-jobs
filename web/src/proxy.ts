import { createServerClient } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

const PUBLIC_PATHS = ['/login', '/auth/callback', '/manifest.webmanifest', '/sw.js', '/kup', '/regulamin', '/polityka-prywatnosci', '/api/stripe', '/premium', '/start', '/zespol'];
const PUBLIC_EXACT = ['/', '/pl'];

export async function proxy(request: NextRequest) {
  let response = NextResponse.next({ request });
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) return response;

  const supabase = createServerClient(url, key, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (toSet) => {
        toSet.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        toSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
      },
    },
  });

  const {
    data: { user },
  } = await supabase.auth.getUser();

  const path = request.nextUrl.pathname;
  if (!user && !PUBLIC_EXACT.includes(path) && !PUBLIC_PATHS.some((p) => path.startsWith(p))) {
    const login = request.nextUrl.clone();
    login.pathname = '/login';
    return NextResponse.redirect(login);
  }
  return response;
}

export const config = {
  // _vercel/: skrypt i zdarzenia Vercel Web Analytics (bez tego przekierowanie na /login blokuje statystyki)
  matcher: ['/((?!_vercel/|_next/static|_next/image|favicon.ico|icon|apple-icon|icons/|kit/|img/|site\.css|robots\.txt|sitemap\.xml).*)'],
};

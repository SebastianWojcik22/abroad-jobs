import type { MetadataRoute } from 'next';
import { siteUrl } from '@/lib/billing';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: '*',
      allow: ['/$', '/pl', '/kup', '/regulamin'],
      disallow: ['/oferty', '/crm', '/tresci', '/ustawienia', '/zrodla', '/premium', '/start', '/login', '/auth', '/api'],
    },
    sitemap: `${siteUrl()}/sitemap.xml`,
  };
}

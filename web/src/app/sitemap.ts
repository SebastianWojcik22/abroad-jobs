import type { MetadataRoute } from 'next';
import { siteUrl } from '@/lib/billing';

export default function sitemap(): MetadataRoute.Sitemap {
  const base = siteUrl();
  return [
    { url: `${base}/`, changeFrequency: 'daily', priority: 1 },
    { url: `${base}/kup`, changeFrequency: 'weekly', priority: 0.8 },
    { url: `${base}/regulamin`, changeFrequency: 'yearly', priority: 0.2 },
  ];
}

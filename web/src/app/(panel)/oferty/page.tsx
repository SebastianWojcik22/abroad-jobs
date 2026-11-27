import { Card, PageTitle } from '@/components/Card';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';

export default async function JobsPage() {
  const supabase = await createClient();
  const { data: jobs } = await supabase
    .from('jobs')
    .select('id, title, employer_name, country, city, review_status')
    .eq('review_status', 'pending')
    .order('published_at', { ascending: false })
    .limit(50);

  return (
    <>
      <PageTitle>{t('jobs.title')}</PageTitle>
      {!jobs?.length ? (
        <Card>
          <p className="text-muted">{t('jobs.empty')}</p>
        </Card>
      ) : (
        <ul className="flex flex-col gap-3">
          {jobs.map((j) => (
            <li key={j.id}>
              <Card>
                <p className="font-semibold">{j.title}</p>
                <p className="text-sm text-muted">
                  {j.employer_name} · {j.city ?? ''} {j.country}
                </p>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

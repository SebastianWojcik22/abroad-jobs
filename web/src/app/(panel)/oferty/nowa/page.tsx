import Link from 'next/link';
import { Card, PageTitle } from '@/components/Card';
import { Field, primaryBtn } from '@/components/Field';
import { getSessionWithRole } from '@/lib/supabase/server';
import { getCountries } from '@/lib/jobs';
import { t } from '@/lib/i18n';
import { createManualJob } from '../actions';

const selectCls = 'h-12 rounded-xl border border-border bg-bg px-3 text-base text-fg outline-none focus:border-accent';
const CURRENCIES = ['EUR', 'CHF', 'NOK', 'SEK', 'DKK', 'ISK', 'GBP', 'PLN'];
const PERIODS = ['hour', 'day', 'week', 'month', 'year'];
const TYPES = ['gross', 'net', 'unknown'];
const ACC = ['unknown', 'included', 'paid', 'not_included'];

function Select({ label, name, options }: { label: string; name: string; options: { value: string; label: string }[] }) {
  return (
    <label className="flex flex-col gap-1 text-sm text-muted">
      {label}
      <select name={name} className={selectCls} defaultValue={options[0]?.value}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export default async function NewManualJobPage() {
  const { supabase, role } = await getSessionWithRole();
  if (role !== 'owner' && role !== 'editor') return <p className="text-muted">{t('jobs.empty')}</p>;
  const countries = Object.values(await getCountries(supabase)).sort((a, b) => a.name_pl.localeCompare(b.name_pl, 'pl'));
  return (
    <>
      <Link href="/oferty" className="mb-3 inline-block py-2 text-sm text-accent">
        {t('jobs.back')}
      </Link>
      <PageTitle>{t('jobs.manual.title')}</PageTitle>
      <Card>
        <p className="mb-4 text-sm text-muted">{t('jobs.manual.rules')}</p>
        <form action={createManualJob} className="flex flex-col gap-3">
          <Field label={t('jobs.manual.jobUrl')} name="job_url" inputMode="url" type="url" required />
          <Field label={t('jobs.manual.titleField')} name="title" required />
          <Select
            label={t('jobs.manual.country')}
            name="country"
            options={countries.map((c) => ({ value: c.country, label: `${c.flag} ${c.name_pl}` }))}
          />
          <Field label={t('jobs.manual.city')} name="city" />
          <Field label={t('jobs.manual.employer')} name="employer_name" />
          <div className="grid grid-cols-2 gap-3">
            <Field label={t('jobs.manual.salaryMin')} name="salary_min" inputMode="decimal" />
            <Field label={t('jobs.manual.salaryMax')} name="salary_max" inputMode="decimal" />
            <Select label={t('jobs.manual.currency')} name="salary_currency" options={CURRENCIES.map((c) => ({ value: c, label: c }))} />
            <Select
              label={t('jobs.manual.period')}
              name="salary_period"
              options={PERIODS.map((p) => ({ value: p, label: t(`jobs.manual.period.${p}`) }))}
            />
          </div>
          <Select
            label={t('jobs.manual.salaryType')}
            name="salary_type"
            options={TYPES.map((v) => ({ value: v, label: t(`jobs.manual.type.${v}`) }))}
          />
          <Field label={t('jobs.manual.salaryRaw')} name="salary_raw" />
          <Select
            label={t('jobs.manual.accommodation')}
            name="accommodation"
            options={ACC.map((v) => ({ value: v, label: t(`jobs.accommodation.${v}`) }))}
          />
          <label className="flex flex-col gap-1 text-sm text-muted">
            {t('jobs.manual.description')}
            <textarea
              name="description"
              rows={6}
              className="rounded-xl border border-border bg-bg p-3 text-base text-fg outline-none focus:border-accent"
            />
          </label>
          <Field label={t('jobs.manual.applyUrl')} name="apply_url" inputMode="url" type="url" />
          <label className="flex min-h-12 items-center gap-3 text-base">
            <input type="checkbox" name="approve" className="size-5" />
            {t('jobs.manual.approve')}
          </label>
          <button className={primaryBtn}>{t('jobs.manual.save')}</button>
        </form>
      </Card>
    </>
  );
}

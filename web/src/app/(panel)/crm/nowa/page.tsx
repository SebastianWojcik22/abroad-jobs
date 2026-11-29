import Link from 'next/link';
import { AgencyForm } from '@/components/AgencyForm';
import { Card, PageTitle } from '@/components/Card';
import { t } from '@/lib/i18n';
import { createAgency } from '../actions';

export default function NewAgencyPage() {
  return (
    <>
      <Link href="/crm" className="mb-3 inline-block py-2 text-sm text-accent">
        {t('crm.back')}
      </Link>
      <PageTitle>{t('crm.add')}</PageTitle>
      <Card>
        <AgencyForm action={createAgency} />
      </Card>
    </>
  );
}

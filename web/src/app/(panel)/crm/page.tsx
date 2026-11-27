import { Card, PageTitle } from '@/components/Card';
import { t } from '@/lib/i18n';

export default function CrmPage() {
  return (
    <>
      <PageTitle>{t('crm.title')}</PageTitle>
      <Card>
        <p className="text-muted">{t('crm.empty')}</p>
      </Card>
    </>
  );
}

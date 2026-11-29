import { Field, primaryBtn } from '@/components/Field';
import { t } from '@/lib/i18n';

type Agency = {
  id?: string;
  name?: string | null;
  phone?: string | null;
  email?: string | null;
  website_url?: string | null;
  offers_url?: string | null;
  city?: string | null;
  target_countries?: string[] | null;
};

export function AgencyForm({ agency, action }: { agency?: Agency; action: (f: FormData) => Promise<void> }) {
  return (
    <form action={action} className="flex flex-col gap-3">
      {agency?.id && <input type="hidden" name="id" value={agency.id} />}
      <Field label={t('crm.field.name')} name="name" defaultValue={agency?.name} required />
      <Field label={t('crm.field.phone')} name="phone" type="tel" inputMode="tel" defaultValue={agency?.phone} />
      <Field label={t('crm.field.email')} name="email" type="email" inputMode="email" defaultValue={agency?.email} />
      <Field label={t('crm.field.website')} name="website_url" inputMode="url" defaultValue={agency?.website_url} />
      <Field label={t('crm.field.offers')} name="offers_url" inputMode="url" defaultValue={agency?.offers_url} />
      <Field label={t('crm.field.city')} name="city" defaultValue={agency?.city} />
      <Field
        label={t('crm.field.countries')}
        name="target_countries"
        defaultValue={(agency?.target_countries ?? []).join(', ')}
      />
      <p className="text-xs text-muted">{t('crm.rodoNote')}</p>
      <button className={primaryBtn}>{t('crm.save')}</button>
    </form>
  );
}

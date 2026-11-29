import { accommodationKey } from '@/lib/jobs';
import { t } from '@/lib/i18n';

type Acc = Parameters<typeof accommodationKey>[0];

export function accommodationText(j: Acc) {
  const { key, vars } = accommodationKey(j);
  if (!vars) return t(key);
  return t(key, { ...vars, period: t(vars.period.slice(1, -1)) });
}

export function AccommodationLine({ job, className = '' }: { job: Acc; className?: string }) {
  const icon = job.accommodation === 'included' ? '🏠' : job.accommodation === 'paid' ? '🏠' : '❔';
  return (
    <p className={className}>
      {icon} {accommodationText(job)}
    </p>
  );
}

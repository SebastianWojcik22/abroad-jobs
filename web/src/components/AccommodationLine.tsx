import { accommodationKey } from '@/lib/jobs';
import { t } from '@/lib/i18n';

type Acc = Parameters<typeof accommodationKey>[0];

export function accommodationText(j: Acc) {
  const { key, vars } = accommodationKey(j);
  if (!vars) return t(key);
  return t(key, { ...vars, period: t(vars.period.slice(1, -1)) });
}

/** Sama wartość do wiersza „Zakwaterowanie” karty (bez powtarzania słowa); brak informacji -> null. */
export function accommodationValue(j: Acc): string | null {
  const { key, vars } = accommodationKey(j);
  if (key.endsWith('.unknown')) return null;
  const k = key.replace('jobs.accommodation.', 'facts.acc.');
  if (!vars) return t(k);
  return t(k, { ...vars, period: t(vars.period.slice(1, -1)) });
}

export function AccommodationLine({ job, className = '' }: { job: Acc; className?: string }) {
  const known = job.accommodation === 'included' || job.accommodation === 'paid';
  return (
    <p className={`flex items-center gap-1.5 ${className}`}>
      <svg
        aria-hidden
        viewBox="0 0 24 24"
        className={`size-4 shrink-0 ${known ? '' : 'opacity-40'}`}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1Z" />
      </svg>
      {accommodationText(job)}
    </p>
  );
}

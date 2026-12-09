import { t } from '@/lib/i18n';

// Twarde blokery (silnik: app/requirements.py) – na czerwono; reszta (język, krótkie doświadczenie) – neutralnie.
export const HARD = /^(studia|zawód z dyplomem|stanowisko kierownicze|papiery zawodowe|uprawnienia$|prawo jazdy|[2-9]\d* lat|[2-9] lata)/;

/** Wymagania z ogłoszenia jako etykiety – żeby przy akceptacji nie trzeba było otwierać oryginału. */
export function Requirements({ list, className = '' }: { list?: string[] | null; className?: string }) {
  if (!list?.length) return null;
  return (
    <p className={`flex flex-wrap gap-1.5 text-xs ${className}`} aria-label={t('jobs.requirements')}>
      {list.map((r) => (
        <span
          key={r}
          className={`rounded-full px-2 py-0.5 ${HARD.test(r) ? 'bg-red-500/12 font-medium text-red-700 dark:text-red-300' : 'border border-border text-muted'}`}
        >
          {HARD.test(r) ? '⛔ ' : ''}
          {r}
        </span>
      ))}
    </p>
  );
}

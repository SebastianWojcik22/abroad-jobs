'use client';
import { useRouter } from 'next/navigation';
import { useState, useTransition } from 'react';
import { setReviewStatus } from '@/app/(panel)/oferty/actions';
import { Card } from '@/components/Card';
import { t } from '@/lib/i18n';
import type { ReviewStatus } from '@/lib/jobs';

type Props = { id: string; status: ReviewStatus; canEdit?: boolean; approveBlocked?: boolean };

/** Przyciski przeglądu. Zapis idzie w tle – nie czekamy na serwer (onDone wywołujemy od razu). */
function Buttons({
  status,
  canEdit = true,
  approveBlocked = false,
  onDone,
}: Props & { onDone: (s: ReviewStatus) => void | Promise<void> }) {
  if (!canEdit) return null;
  const btn = (to: ReviewStatus, cls: string, label: string) => (
    <button type="button" onClick={() => onDone(to)} className={`w-full rounded-xl active:scale-[0.98] ${cls}`}>
      {label}
    </button>
  );
  if (status !== 'pending') return btn('pending', 'h-12 border border-border text-sm', t('jobs.restore'));
  return (
    <div className="grid grid-cols-2 gap-2">
      {btn('rejected', 'h-14 border border-border text-base font-medium', `✕ ${t('jobs.reject')}`)}
      {approveBlocked ? (
        <button
          type="button"
          disabled
          className="h-14 w-full rounded-xl border border-border px-2 text-sm leading-tight text-muted"
        >
          {t('check.noSalaryApprove')}
        </button>
      ) : (
        btn('approved', 'h-14 bg-accent text-base font-semibold text-white dark:text-black', `✓ ${t('jobs.approve')}`)
      )}
    </div>
  );
}

async function save(id: string, status: ReviewStatus) {
  const fd = new FormData();
  fd.set('id', id);
  fd.set('status', status);
  await setReviewStatus(fd);
}

/** Strona oferty: zapis, potem odświeżenie statusu. */
export function ReviewButtons(props: Props) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [error, setError] = useState(false);
  return (
    <div className={pending ? 'opacity-60' : ''}>
      <Buttons
        {...props}
        onDone={(s) =>
          start(async () => {
            setError(false);
            try {
              await save(props.id, s);
              router.refresh();
            } catch {
              setError(true);
            }
          })
        }
      />
      {error && <p className="mt-2 text-sm text-red-600">{t('jobs.saveError')}</p>}
    </div>
  );
}

/** Karta na liście: po kliknięciu znika od razu, zapis leci w tle; przy błędzie wraca z komunikatem. */
export function ReviewCard({ children, ...props }: Props & { children: React.ReactNode }) {
  const [hidden, setHidden] = useState(false);
  const [error, setError] = useState(false);
  const [, start] = useTransition();
  if (hidden) return null;
  return (
    <Card>
      {children}
      <div className="mt-3">
        <Buttons
          {...props}
          onDone={(s) => {
            setHidden(true);
            setError(false);
            start(async () => {
              try {
                await save(props.id, s);
              } catch {
                setHidden(false);
                setError(true);
              }
            });
          }}
        />
        {error && <p className="mt-2 text-sm text-red-600">{t('jobs.saveError')}</p>}
      </div>
    </Card>
  );
}

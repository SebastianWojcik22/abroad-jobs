import { setReviewStatus } from '@/app/(panel)/oferty/actions';
import { t } from '@/lib/i18n';
import type { ReviewStatus } from '@/lib/jobs';

export function ReviewButtons({ id, status, canEdit = true }: { id: string; status: ReviewStatus; canEdit?: boolean }) {
  if (!canEdit) return null;
  if (status !== 'pending') {
    return (
      <form action={setReviewStatus}>
        <input type="hidden" name="id" value={id} />
        <input type="hidden" name="status" value="pending" />
        <button className="h-12 w-full rounded-xl border border-border text-sm active:scale-[0.98]">
          {t('jobs.restore')}
        </button>
      </form>
    );
  }
  return (
    <div className="grid grid-cols-2 gap-2">
      <form action={setReviewStatus}>
        <input type="hidden" name="id" value={id} />
        <input type="hidden" name="status" value="rejected" />
        <button className="h-14 w-full rounded-xl border border-border text-base font-medium active:scale-[0.98]">
          ✕ {t('jobs.reject')}
        </button>
      </form>
      <form action={setReviewStatus}>
        <input type="hidden" name="id" value={id} />
        <input type="hidden" name="status" value="approved" />
        <button className="h-14 w-full rounded-xl bg-accent text-base font-semibold text-white active:scale-[0.98] dark:text-black">
          ✓ {t('jobs.approve')}
        </button>
      </form>
    </div>
  );
}

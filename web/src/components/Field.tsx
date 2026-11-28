export function Field({
  label,
  name,
  defaultValue,
  type = 'text',
  inputMode,
  required,
}: {
  label: string;
  name: string;
  defaultValue?: string | null;
  type?: string;
  inputMode?: React.HTMLAttributes<HTMLInputElement>['inputMode'];
  required?: boolean;
}) {
  return (
    <label className="flex flex-col gap-1 text-sm text-muted">
      {label}
      <input
        name={name}
        type={type}
        inputMode={inputMode}
        required={required}
        defaultValue={defaultValue ?? ''}
        className="h-12 rounded-xl border border-border bg-bg px-3 text-base text-fg outline-none focus:border-accent"
      />
    </label>
  );
}

export const primaryBtn =
  'h-14 w-full rounded-xl bg-accent text-base font-semibold text-white active:scale-[0.98] dark:text-black';

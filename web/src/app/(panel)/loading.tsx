export default function Loading() {
  return (
    <div aria-busy="true" aria-live="polite">
      <div className="fixed inset-x-0 top-0 z-20 h-1 overflow-hidden bg-accent/20">
        <div className="h-full w-1/3 animate-[loadbar_1s_ease-in-out_infinite] bg-accent" />
      </div>
      <div className="mb-4 h-8 w-40 animate-pulse rounded-lg bg-border" />
      {[0, 1, 2].map((i) => (
        <div key={i} className="mb-3 h-36 animate-pulse rounded-2xl border border-border bg-card" />
      ))}
    </div>
  );
}

import { parseDescription } from '@/lib/description';

/** Opis oferty w jednym szablonie: nagłówki, akapity, punkty i tabelka pól. Treść 1:1 z ogłoszenia. */
export function JobDescription({
  text,
  title,
  employer,
  className = '',
}: {
  text: string | null | undefined;
  title?: string;
  employer?: string | null;
  className?: string;
}) {
  const blocks = parseDescription(text, title ?? '', employer ?? '');
  if (!blocks.length) return null;
  return (
    <div className={`jd ${className}`}>
      {blocks.map((b, i) => {
        if (b.type === 'h') return <h4 key={i}>{b.text}</h4>;
        if (b.type === 'p') return <p key={i}>{b.text}</p>;
        if (b.type === 'ul')
          return (
            <ul key={i}>
              {b.items.map((it, k) => (
                <li key={k}>{it}</li>
              ))}
            </ul>
          );
        return (
          <dl key={i}>
            {b.rows.map(([k, v], r) => (
              <div key={r}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        );
      })}
    </div>
  );
}

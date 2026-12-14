/** Baza (PostgREST) oddaje najwyżej 1000 wierszy na zapytanie. Pobiera kolejne paczki, aż przyjdzie niepełna. */
export const PAGE_ROWS = 1000;

export async function fetchAll<T>(
  page: (from: number, to: number) => PromiseLike<{ data: T[] | null; error: unknown }>,
  max = 20000,
): Promise<T[]> {
  const out: T[] = [];
  for (let from = 0; from < max; from += PAGE_ROWS) {
    const { data, error } = await page(from, from + PAGE_ROWS - 1);
    if (error) throw error;
    out.push(...(data ?? []));
    if (!data || data.length < PAGE_ROWS) break;
  }
  return out;
}

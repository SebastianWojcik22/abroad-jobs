import { redirect } from 'next/navigation';

/** Wspólny adres marki: kierujemy na wersję kraju. Dziś jest jeden rynek (Polska); kolejne dostaną własne ścieżki (/cz, /ro…). */
export default function Root() {
  redirect('/pl');
}

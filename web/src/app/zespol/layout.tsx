import type { Metadata } from 'next';

// Ukryta strona logowania zespołu: nie linkujemy jej, nie indeksujemy.
export const metadata: Metadata = { title: 'Zespół', robots: { index: false, follow: false } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}

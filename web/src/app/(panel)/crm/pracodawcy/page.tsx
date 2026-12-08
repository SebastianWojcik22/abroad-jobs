import { EmployersList, type EmployerSearch } from '@/components/EmployersList';

export default async function EmployersPage({ searchParams }: { searchParams: Promise<EmployerSearch> }) {
  return <EmployersList sp={await searchParams} kind="jobs" />;
}

import { EmployersList, type EmployerSearch } from '@/components/EmployersList';

export default async function DirectoryPage({ searchParams }: { searchParams: Promise<EmployerSearch> }) {
  return <EmployersList sp={await searchParams} kind="directory" />;
}

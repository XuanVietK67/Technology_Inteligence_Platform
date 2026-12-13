import { Suspense } from "react";
import { TrendingFilters } from "@/components/TrendingFilters";
import { TrendingResults } from "@/components/TrendingResults";
import { fetchTrending, parseTrendingQuery } from "@/lib/api/trending";

type SearchParams = Record<string, string | string[] | undefined>;

async function TrendingContent({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const query = parseTrendingQuery(await searchParams);
  const result = await fetchTrending(query);

  return (
    <>
      <TrendingFilters query={query} />
      <TrendingResults result={result} query={query} />
    </>
  );
}

export default function TrendingPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 p-8">
      <h1 className="text-3xl font-semibold tracking-tight">Trending</h1>
      <Suspense
        fallback={
          <p className="text-sm text-neutral-500 dark:text-neutral-400">
            Loading trending documents...
          </p>
        }
      >
        <TrendingContent searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

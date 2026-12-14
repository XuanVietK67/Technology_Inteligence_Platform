import { Suspense } from "react";
import { AppFrame } from "@/components/AppFrame";
import { TableSkeleton } from "@/components/Skeletons";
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
    <AppFrame active="trending" title="Trending">
      <div className="flex flex-col gap-6">
        <Suspense
          fallback={<TableSkeleton label="Loading trending documents" />}
        >
          <TrendingContent searchParams={searchParams} />
        </Suspense>
      </div>
    </AppFrame>
  );
}

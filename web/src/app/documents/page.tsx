import { Suspense } from "react";
import { AppFrame } from "@/components/AppFrame";
import { DocumentFilters } from "@/components/DocumentFilters";
import { DocumentResults } from "@/components/DocumentResults";
import { TableSkeleton } from "@/components/Skeletons";
import { fetchDocuments, parseDocumentQuery } from "@/lib/api/documents";

type SearchParams = Record<string, string | string[] | undefined>;

async function DocumentsContent({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const query = parseDocumentQuery(await searchParams);
  const result = await fetchDocuments(query);

  return (
    <>
      <DocumentFilters query={query} />
      <DocumentResults result={result} query={query} />
    </>
  );
}

export default function DocumentsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  return (
    <AppFrame active="documents" title="Documents">
      <div className="flex flex-col gap-6">
        <Suspense fallback={<TableSkeleton label="Loading documents" />}>
          <DocumentsContent searchParams={searchParams} />
        </Suspense>
      </div>
    </AppFrame>
  );
}

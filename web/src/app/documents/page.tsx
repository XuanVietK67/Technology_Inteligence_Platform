import { Suspense } from "react";
import { DocumentFilters } from "@/components/DocumentFilters";
import { DocumentResults } from "@/components/DocumentResults";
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
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 p-8">
      <h1 className="text-3xl font-semibold tracking-tight">Documents</h1>
      <Suspense
        fallback={
          <p className="text-sm text-neutral-500 dark:text-neutral-400">
            Loading documents...
          </p>
        }
      >
        <DocumentsContent searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

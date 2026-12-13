import Link from "next/link";
import { Suspense } from "react";
import { DocumentDetailView } from "@/components/DocumentDetailView";
import { fetchDocument } from "@/lib/api/documents";

async function DocumentDetailContent({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const result = await fetchDocument(id);

  return <DocumentDetailView result={result} />;
}

export default function DocumentDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 p-8">
      <div>
        <Link
          href="/documents"
          className="text-sm font-medium text-neutral-600 underline-offset-4 hover:text-neutral-900 hover:underline dark:text-neutral-400 dark:hover:text-neutral-100"
        >
          Back to documents
        </Link>
      </div>
      <Suspense
        fallback={
          <p className="text-sm text-neutral-500 dark:text-neutral-400">
            Loading document...
          </p>
        }
      >
        <DocumentDetailContent params={params} />
      </Suspense>
    </main>
  );
}

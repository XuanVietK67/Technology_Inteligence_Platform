import { Suspense } from "react";
import { AppFrame } from "@/components/AppFrame";
import { DocumentDetailView } from "@/components/DocumentDetailView";
import { DetailSkeleton } from "@/components/Skeletons";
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
    <Suspense
      fallback={
        <AppFrame
          active="documents"
          title="Document"
          breadcrumbs={[
            { label: "Documents", href: "/documents" },
            { label: "Document" },
          ]}
        >
          <DetailSkeleton />
        </AppFrame>
      }
    >
      <DocumentDetailContent params={params} />
    </Suspense>
  );
}

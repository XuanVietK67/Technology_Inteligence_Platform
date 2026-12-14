import Link from "next/link";
import { ExternalLink, FileX2 } from "lucide-react";
import { AppFrame } from "@/components/AppFrame";
import { RetryButton } from "@/components/RetryButton";
import { formatDate, formatNumber } from "@/design-system/core/lib/format";
import { Badge } from "@/design-system/core/ui/badge/badge";
import { Button } from "@/design-system/core/ui/button/button";
import { EmptyState } from "@/design-system/core/ui/empty-state/empty-state";
import {
  SOURCE_LABELS,
  TYPE_LABELS,
  type DocumentDetail,
  type DocumentDetailResult,
} from "@/lib/api/documents";
import { formatUtcDate } from "@/lib/format";

export interface DocumentDetailViewProps {
  result: DocumentDetailResult;
}

function buildTopicHref(topic: string): string {
  return `/documents?${new URLSearchParams({ topic }).toString()}`;
}

function formatMetrics(metrics: Record<string, number>): string | null {
  const entries = Object.entries(metrics);
  if (entries.length === 0) {
    return null;
  }

  return entries
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([metric, value]) => {
      const label =
        value === 1 && metric.endsWith("s") ? metric.slice(0, -1) : metric;
      return `${formatNumber(value)} ${label}`;
    })
    .join(" · ");
}

function formatRelationLabel(
  relation: DocumentDetail["relations"][number],
): string {
  if (relation.relation_type === "has_code") {
    return relation.direction === "outgoing" ? "Code" : "Paper";
  }
  if (relation.relation_type === "cites") {
    return relation.direction === "outgoing" ? "Cites" : "Cited by";
  }
  if (relation.relation_type === "mentions") {
    return relation.direction === "outgoing" ? "Mentions" : "Mentioned in";
  }
  return relation.relation_type;
}

export function DocumentDetailView({ result }: DocumentDetailViewProps) {
  if (result.status === "not_found") {
    return (
      <AppFrame
        active="documents"
        title="Document not found"
        breadcrumbs={[
          { label: "Documents", href: "/documents" },
          { label: "Document not found" },
        ]}
      >
        <EmptyState
          icon={<FileX2 aria-hidden="true" />}
          title="No matching document"
          description="This document does not exist or was removed."
          action={
            <Button variant="secondary" asChild>
              <Link href="/documents">Back to documents</Link>
            </Button>
          }
        />
      </AppFrame>
    );
  }

  if (result.status === "error") {
    return (
      <AppFrame
        active="documents"
        title="Document"
        breadcrumbs={[
          { label: "Documents", href: "/documents" },
          { label: "Document" },
        ]}
      >
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-status-danger-surface p-4 text-sm text-status-danger"
        >
          <p className="font-medium">Could not load this document.</p>
          <RetryButton />
        </div>
      </AppFrame>
    );
  }

  const doc = result.data;
  const utcDate = formatUtcDate(doc.published_at);
  const formattedDate = utcDate ? formatDate(utcDate) : null;
  const hasSummary =
    doc.description !== null || formattedDate !== null || doc.topics.length > 0;

  return (
    <AppFrame
      active="documents"
      title={doc.title}
      breadcrumbs={[
        { label: "Documents", href: "/documents" },
        { label: doc.title },
      ]}
      subtitle={<Badge variant="info">{TYPE_LABELS[doc.type]}</Badge>}
      actions={
        <Button variant="primary" asChild>
          <a href={doc.canonical_url} target="_blank" rel="noreferrer">
            <ExternalLink aria-hidden="true" className="size-4" />
            Open original
          </a>
        </Button>
      }
    >
      <article className="flex flex-col gap-6">
        {hasSummary && (
          <section className="flex flex-col gap-4 rounded-lg border border-border bg-surface-raised p-5">
            {doc.description !== null && (
              <p className="text-sm break-words text-text">{doc.description}</p>
            )}

            {utcDate && formattedDate && (
              <p className="text-xs text-text-muted">
                Published{" "}
                <time dateTime={utcDate} className="tabular-nums text-text">
                  {formattedDate}
                </time>
              </p>
            )}

            {doc.topics.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {doc.topics.map((topic, index) => (
                  <Link
                    key={`${topic}-${index}`}
                    href={buildTopicHref(topic)}
                    className="rounded-sm border border-border bg-surface px-2 py-0.5 text-xs text-text-muted transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                  >
                    {topic}
                  </Link>
                ))}
              </div>
            )}
          </section>
        )}

        <section className="flex flex-col gap-3 rounded-lg border border-border bg-surface-raised p-5">
          <h2 className="text-base font-semibold text-text">Sources</h2>
          <ul className="divide-y divide-border">
            {doc.records.map((record) => {
              const metricsLine = formatMetrics(record.metrics);

              return (
                <li
                  key={record.id}
                  className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0"
                >
                  <a
                    href={record.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="w-fit text-sm font-medium text-text-link underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                  >
                    {SOURCE_LABELS[record.source]}
                  </a>
                  {metricsLine !== null && (
                    <p className="text-xs tabular-nums text-text-muted">
                      {metricsLine}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
        </section>

        {doc.relations.length > 0 && (
          <section className="flex flex-col gap-3 rounded-lg border border-border bg-surface-raised p-5">
            <h2 className="text-base font-semibold text-text">Related</h2>
            <ul className="divide-y divide-border">
              {doc.relations.map((relation) => (
                <li
                  key={`${relation.relation_type}-${relation.direction}-${relation.document.id}`}
                  className="flex flex-col gap-2 py-3 first:pt-0 last:pb-0"
                >
                  <div className="flex flex-wrap items-baseline gap-2">
                    <Badge variant="neutral">
                      {formatRelationLabel(relation)}
                    </Badge>
                    <Link
                      href={`/documents/${relation.document.id}`}
                      className="text-sm font-medium break-words text-text-link underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                    >
                      {relation.document.title}
                    </Link>
                  </div>
                  {relation.document.sources.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {relation.document.sources.map((source) => (
                        <Badge key={source} variant="neutral">
                          {SOURCE_LABELS[source]}
                        </Badge>
                      ))}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </section>
        )}
      </article>
    </AppFrame>
  );
}

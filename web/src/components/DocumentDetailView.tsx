import Link from "next/link";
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
      return `${value.toLocaleString("en-US")} ${label}`;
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
      <p className="text-sm text-neutral-600 dark:text-neutral-400">
        Document not found.
      </p>
    );
  }

  if (result.status === "error") {
    return (
      <p
        role="alert"
        className="text-sm font-medium text-red-700 dark:text-red-400"
      >
        Could not load this document. Try again later.
      </p>
    );
  }

  const doc = result.data;
  const publishedDate = formatUtcDate(doc.published_at);

  return (
    <article className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-3 text-xs text-neutral-500 dark:text-neutral-400">
          <span className="rounded bg-neutral-100 px-2 py-0.5 font-medium text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300">
            {TYPE_LABELS[doc.type]}
          </span>
          {publishedDate && (
            <time dateTime={publishedDate}>{publishedDate}</time>
          )}
        </div>

        <h1 className="text-3xl font-semibold tracking-tight">{doc.title}</h1>

        <div>
          <a
            href={doc.canonical_url}
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium underline-offset-4 hover:underline"
          >
            Open original
          </a>
        </div>

        {doc.description !== null && (
          <p className="text-sm text-neutral-700 dark:text-neutral-300">
            {doc.description}
          </p>
        )}

        {doc.topics.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {doc.topics.map((topic, index) => (
              <Link
                key={`${topic}-${index}`}
                href={buildTopicHref(topic)}
                className="rounded-full border border-neutral-300 px-2.5 py-0.5 text-xs text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-800"
              >
                {topic}
              </Link>
            ))}
          </div>
        )}
      </header>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold tracking-tight">Sources</h2>
        <ul className="flex flex-col gap-3">
          {doc.records.map((record) => {
            const metricsLine = formatMetrics(record.metrics);

            return (
              <li
                key={record.id}
                className="flex flex-col gap-1 rounded-lg border border-neutral-200 p-4 dark:border-neutral-800"
              >
                <a
                  href={record.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="w-fit text-sm font-medium underline-offset-4 hover:underline"
                >
                  {SOURCE_LABELS[record.source]}
                </a>
                {metricsLine !== null && (
                  <p className="text-xs text-neutral-600 dark:text-neutral-400">
                    {metricsLine}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      {doc.relations.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">Related</h2>
          <ul className="flex flex-col gap-3">
            {doc.relations.map((relation) => (
              <li
                key={`${relation.relation_type}-${relation.direction}-${relation.document.id}`}
                className="flex flex-col gap-2 rounded-lg border border-neutral-200 p-4 dark:border-neutral-800"
              >
                <div className="flex flex-wrap items-baseline gap-2">
                  <span className="rounded bg-neutral-100 px-2 py-0.5 text-xs font-medium text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300">
                    {formatRelationLabel(relation)}
                  </span>
                  <Link
                    href={`/documents/${relation.document.id}`}
                    className="text-sm font-semibold underline-offset-4 hover:underline"
                  >
                    {relation.document.title}
                  </Link>
                </div>
                {relation.document.sources.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {relation.document.sources.map((source) => (
                      <span
                        key={source}
                        className="rounded bg-neutral-100 px-2 py-0.5 text-xs font-medium text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300"
                      >
                        {SOURCE_LABELS[source]}
                      </span>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  );
}

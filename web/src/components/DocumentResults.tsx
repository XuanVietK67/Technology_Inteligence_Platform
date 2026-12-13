import Link from "next/link";
import {
  SOURCE_LABELS,
  TYPE_LABELS,
  type DocumentQuery,
  type DocumentsResult,
} from "@/lib/api/documents";
import { formatUtcDate } from "@/lib/format";

export interface DocumentResultsProps {
  result: DocumentsResult;
  query: DocumentQuery;
}

function buildTopicHref(topic: string): string {
  return `/documents?${new URLSearchParams({ topic }).toString()}`;
}

function buildPageHref(query: DocumentQuery, targetPage: number): string {
  const params = new URLSearchParams();
  if (query.q) {
    params.set("q", query.q);
  }
  if (query.source) {
    params.set("source", query.source);
  }
  if (query.topic) {
    params.set("topic", query.topic);
  }
  if (query.published_from) {
    params.set("published_from", query.published_from);
  }
  if (query.published_to) {
    params.set("published_to", query.published_to);
  }
  if (targetPage > 1) {
    params.set("page", String(targetPage));
  }
  const queryString = params.toString();
  return queryString ? `/documents?${queryString}` : "/documents";
}

export function DocumentResults({ result, query }: DocumentResultsProps) {
  if (result.status === "invalid") {
    return (
      <p
        role="alert"
        className="text-sm font-medium text-red-700 dark:text-red-400"
      >
        Invalid filters. Check the dates and try again.
      </p>
    );
  }

  if (result.status === "error") {
    return (
      <p
        role="alert"
        className="text-sm font-medium text-red-700 dark:text-red-400"
      >
        Could not load documents. Try again later.
      </p>
    );
  }

  const { items, total, page, page_size } = result.data;
  const pages = Math.max(1, Math.ceil(total / page_size));
  const countLabel = total === 1 ? "1 result" : `${total} results`;

  return (
    <section className="flex flex-col gap-4">
      <p className="text-sm font-medium text-neutral-600 dark:text-neutral-400">
        {countLabel}
      </p>

      {items.length === 0 ? (
        <p className="text-sm text-neutral-600 dark:text-neutral-400">
          No documents match these filters.
        </p>
      ) : (
        <ul className="flex flex-col gap-4">
          {items.map((item) => {
            const publishedDate = formatUtcDate(item.published_at);

            return (
              <li
                key={item.id}
                className="flex flex-col gap-2 rounded-lg border border-neutral-200 p-4 dark:border-neutral-800"
              >
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <div className="flex flex-wrap items-baseline gap-3">
                    <h2 className="text-base font-semibold tracking-tight">
                      <a
                        href={item.canonical_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline-offset-4 hover:underline"
                      >
                        {item.title}
                      </a>
                    </h2>
                    <Link
                      href={`/documents/${item.id}`}
                      className="text-xs font-medium text-neutral-600 underline-offset-4 hover:text-neutral-900 hover:underline dark:text-neutral-400 dark:hover:text-neutral-100"
                    >
                      Details
                    </Link>
                  </div>
                  {publishedDate && (
                    <time
                      dateTime={publishedDate}
                      className="text-xs text-neutral-500 dark:text-neutral-400"
                    >
                      {publishedDate}
                    </time>
                  )}
                </div>

                <div className="flex flex-wrap gap-1.5">
                  <span className="rounded bg-neutral-100 px-2 py-0.5 text-xs font-medium text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300">
                    {TYPE_LABELS[item.type]}
                  </span>
                  {item.sources.map((source) => (
                    <span
                      key={source}
                      className="rounded bg-neutral-100 px-2 py-0.5 text-xs font-medium text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300"
                    >
                      {SOURCE_LABELS[source]}
                    </span>
                  ))}
                </div>

                {item.description !== null && (
                  <p className="text-sm text-neutral-700 dark:text-neutral-300">
                    {item.description}
                  </p>
                )}

                {item.topics.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {item.topics.map((topic, index) => (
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
              </li>
            );
          })}
        </ul>
      )}

      {total > 0 && (
        <nav
          aria-label="Pagination"
          className="flex items-center justify-between border-t border-neutral-200 pt-4 text-sm dark:border-neutral-800"
        >
          <div>
            {page > 1 && (
              <Link
                href={buildPageHref(query, page - 1)}
                className="font-medium underline-offset-4 hover:underline"
              >
                Previous
              </Link>
            )}
          </div>
          <span className="text-neutral-600 dark:text-neutral-400">
            Page {page} of {pages}
          </span>
          <div>
            {page < pages && (
              <Link
                href={buildPageHref(query, page + 1)}
                className="font-medium underline-offset-4 hover:underline"
              >
                Next
              </Link>
            )}
          </div>
        </nav>
      )}
    </section>
  );
}

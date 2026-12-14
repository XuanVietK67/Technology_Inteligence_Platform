import Link from "next/link";
import { TrendingUp } from "lucide-react";
import { RetryButton } from "@/components/RetryButton";
import { formatDate, formatNumber } from "@/design-system/core/lib/format";
import { Badge } from "@/design-system/core/ui/badge/badge";
import { Button } from "@/design-system/core/ui/button/button";
import { EmptyState } from "@/design-system/core/ui/empty-state/empty-state";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/design-system/core/ui/table/table";
import { SOURCE_LABELS, TYPE_LABELS } from "@/lib/api/documents";
import type {
  TrendingQuery,
  TrendingResult,
  TrendingSignal,
  TrendingWindow,
} from "@/lib/api/trending";
import { formatUtcDate } from "@/lib/format";

export interface TrendingResultsProps {
  result: TrendingResult;
  query: TrendingQuery;
}

const SINGULAR_METRICS: Record<TrendingSignal["metric"], string> = {
  stars: "star",
  points: "point",
  upvotes: "upvote",
  likes: "like",
};

function formatSignal(signal: TrendingSignal): string {
  const metricLabel =
    signal.delta === 1 ? SINGULAR_METRICS[signal.metric] : signal.metric;
  return `+${formatNumber(signal.delta)} ${metricLabel} on ${SOURCE_LABELS[signal.source]}`;
}

function buildTopicHref(window: TrendingWindow, topic: string): string {
  const params = new URLSearchParams();
  params.set("window", window);
  params.set("topic", topic);
  return `/trending?${params.toString()}`;
}

function buildPageHref(query: TrendingQuery, targetPage: number): string {
  const params = new URLSearchParams();
  if (query.window) {
    params.set("window", query.window);
  }
  if (query.source) {
    params.set("source", query.source);
  }
  if (query.topic) {
    params.set("topic", query.topic);
  }
  if (targetPage > 1) {
    params.set("page", String(targetPage));
  }
  const queryString = params.toString();
  return queryString ? `/trending?${queryString}` : "/trending";
}

export function TrendingResults({ result, query }: TrendingResultsProps) {
  if (result.status === "invalid") {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-status-danger-surface p-4 text-sm text-status-danger"
      >
        <p className="font-medium">
          Invalid filters. Check them and try again.
        </p>
        <Button variant="secondary" size="sm" asChild>
          <Link href="/trending">Clear filters</Link>
        </Button>
      </div>
    );
  }

  if (result.status === "error") {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-status-danger-surface p-4 text-sm text-status-danger"
      >
        <p className="font-medium">Could not load trending documents.</p>
        <RetryButton />
      </div>
    );
  }

  const { window: activeWindow, items, total, page, page_size } = result.data;
  const pages = Math.max(1, Math.ceil(total / page_size));
  const countLabel =
    total === 1 ? "1 result" : `${formatNumber(total)} results`;

  return (
    <section className="flex flex-col gap-4">
      <p className="text-sm font-medium tabular-nums text-text-muted">
        {countLabel}
      </p>

      {items.length === 0 ? (
        <EmptyState
          icon={<TrendingUp aria-hidden="true" />}
          title="No trending documents for these filters"
          description="Try choosing a different time window, source, or topic."
          action={
            <Button variant="secondary" asChild>
              <Link href="/trending">Clear filters</Link>
            </Button>
          }
        />
      ) : (
        <>
          <Table label="Trending documents" aria-label="Trending documents">
            <TableHeader>
              <TableRow>
                <TableHead className="min-w-64">Title</TableHead>
                <TableHead numeric className="min-w-20">
                  Score
                </TableHead>
                <TableHead className="min-w-44">Signals</TableHead>
                <TableHead className="min-w-28">Type</TableHead>
                <TableHead className="min-w-36">Sources</TableHead>
                <TableHead className="min-w-28 whitespace-nowrap">
                  Published
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((item) => {
                const utcDate = formatUtcDate(item.published_at);
                const formattedDate = utcDate ? formatDate(utcDate) : null;

                return (
                  <TableRow key={item.id}>
                    <TableCell className="min-w-64 max-w-xl py-2.5 align-top">
                      <div className="flex flex-col gap-1.5">
                        <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
                          <a
                            href={item.canonical_url}
                            target="_blank"
                            rel="noreferrer"
                            className="font-medium break-words text-text-link underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                          >
                            {item.title}
                          </a>
                          <Link
                            href={`/documents/${item.id}`}
                            className="shrink-0 text-xs font-medium text-text-muted underline-offset-4 hover:text-text hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                          >
                            Details
                          </Link>
                        </div>

                        {item.description !== null && (
                          <p className="text-sm break-words text-text-muted">
                            {item.description}
                          </p>
                        )}

                        {item.topics.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {item.topics.map((topic, index) => (
                              <Link
                                key={`${topic}-${index}`}
                                href={buildTopicHref(activeWindow, topic)}
                                className="rounded-sm border border-border bg-surface px-2 py-0.5 text-xs text-text-muted transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                              >
                                {topic}
                              </Link>
                            ))}
                          </div>
                        )}
                      </div>
                    </TableCell>

                    <TableCell numeric className="py-2.5 align-top font-medium">
                      {item.score.toFixed(2)}
                    </TableCell>

                    <TableCell className="min-w-44 py-2.5 align-top">
                      {item.signals.length > 0 && (
                        <ul className="flex flex-col gap-0.5 text-xs tabular-nums text-text-muted">
                          {item.signals.map((signal) => (
                            <li
                              key={`${signal.source}-${signal.metric}`}
                              className="whitespace-nowrap"
                            >
                              {formatSignal(signal)}
                            </li>
                          ))}
                        </ul>
                      )}
                    </TableCell>

                    <TableCell className="py-2.5 align-top whitespace-nowrap">
                      <Badge variant="info">{TYPE_LABELS[item.type]}</Badge>
                    </TableCell>

                    <TableCell className="py-2.5 align-top">
                      <div className="flex flex-wrap gap-1.5">
                        {item.sources.map((source) => (
                          <Badge key={source} variant="neutral">
                            {SOURCE_LABELS[source]}
                          </Badge>
                        ))}
                      </div>
                    </TableCell>

                    <TableCell className="py-2.5 align-top tabular-nums whitespace-nowrap text-text-muted">
                      {utcDate && formattedDate && (
                        <time dateTime={utcDate}>{formattedDate}</time>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>

          <nav
            aria-label="Pagination"
            className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-sm"
          >
            <div className="min-w-20">
              {page > 1 && (
                <Button variant="outline" size="sm" asChild>
                  <Link href={buildPageHref(query, page - 1)}>Previous</Link>
                </Button>
              )}
            </div>
            <span className="tabular-nums text-text-muted">
              Page {formatNumber(page)} of {formatNumber(pages)}
            </span>
            <div className="flex min-w-20 justify-end">
              {page < pages && (
                <Button variant="outline" size="sm" asChild>
                  <Link href={buildPageHref(query, page + 1)}>Next</Link>
                </Button>
              )}
            </div>
          </nav>
        </>
      )}
    </section>
  );
}

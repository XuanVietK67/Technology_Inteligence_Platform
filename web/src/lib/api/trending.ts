import { firstTrimmed, SOURCE_LABELS } from "./documents";
import { DEFAULT_API_URL } from "./health";
import type { paths } from "./schema";

export type TrendingQuery = NonNullable<
  paths["/trending"]["get"]["parameters"]["query"]
>;

export type TrendingPage =
  paths["/trending"]["get"]["responses"][200]["content"]["application/json"];

export type TrendingItem = TrendingPage["items"][number];

export type TrendingSignal = TrendingItem["signals"][number];

export type TrendingWindow = TrendingPage["window"];

export type TrendingSource = NonNullable<TrendingQuery["source"]>;

export type TrendingResult =
  | { status: "ok"; data: TrendingPage }
  | { status: "invalid" }
  | { status: "error" };

export const TRENDING_WINDOWS: readonly {
  value: TrendingWindow;
  label: string;
}[] = [
  { value: "24h", label: "Last 24 hours" },
  { value: "7d", label: "Last 7 days" },
];

export const TRENDING_SOURCES: readonly {
  value: TrendingSource;
  label: string;
}[] = [
  { value: "github", label: SOURCE_LABELS.github },
  { value: "hackernews", label: SOURCE_LABELS.hackernews },
  { value: "hf_daily_papers", label: SOURCE_LABELS.hf_daily_papers },
  { value: "hf_hub", label: SOURCE_LABELS.hf_hub },
];

const VALID_WINDOWS = new Set<string>(TRENDING_WINDOWS.map((w) => w.value));
const VALID_SOURCES = new Set<string>(TRENDING_SOURCES.map((s) => s.value));
const DEFAULT_TIMEOUT_MS = 5000;

function isTrendingWindow(value: string): value is TrendingWindow {
  return VALID_WINDOWS.has(value);
}

function isTrendingSource(value: string): value is TrendingSource {
  return VALID_SOURCES.has(value);
}

function isTrendingPage(value: unknown): value is TrendingPage {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.window === "string" &&
    isTrendingWindow(candidate.window) &&
    Array.isArray(candidate.items) &&
    typeof candidate.total === "number" &&
    Number.isFinite(candidate.total) &&
    typeof candidate.page === "number" &&
    Number.isFinite(candidate.page) &&
    typeof candidate.page_size === "number" &&
    Number.isFinite(candidate.page_size)
  );
}

export function parseTrendingQuery(
  searchParams: Record<string, string | string[] | undefined>,
): TrendingQuery {
  const query: TrendingQuery = {};

  const windowValue = firstTrimmed(searchParams.window);
  if (windowValue !== undefined && isTrendingWindow(windowValue)) {
    query.window = windowValue;
  }

  const source = firstTrimmed(searchParams.source);
  if (source !== undefined && isTrendingSource(source)) {
    query.source = source;
  }

  const topic = firstTrimmed(searchParams.topic);
  if (topic !== undefined) {
    query.topic = topic;
  }

  const pageRaw = firstTrimmed(searchParams.page);
  if (pageRaw !== undefined && /^\d+$/.test(pageRaw)) {
    const page = Number.parseInt(pageRaw, 10);
    if (Number.isSafeInteger(page) && page >= 1) {
      query.page = page;
    }
  }

  return query;
}

export async function fetchTrending(
  query: TrendingQuery,
  apiUrl = process.env.API_URL || DEFAULT_API_URL,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<TrendingResult> {
  const baseUrl = apiUrl.replace(/\/+$/, "");
  const params = new URLSearchParams();

  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === "") {
      continue;
    }
    params.set(key, String(value));
  }

  const queryString = params.toString();
  const url = queryString
    ? `${baseUrl}/trending?${queryString}`
    : `${baseUrl}/trending`;

  try {
    const response = await fetch(url, {
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });

    if (response.status === 422) {
      return { status: "invalid" };
    }

    if (!response.ok) {
      return { status: "error" };
    }

    const body: unknown = await response.json();
    if (!isTrendingPage(body)) {
      return { status: "error" };
    }

    return { status: "ok", data: body };
  } catch {
    return { status: "error" };
  }
}

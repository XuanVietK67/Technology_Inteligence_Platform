import { DEFAULT_API_URL } from "./health";
import type { paths } from "./schema";

export type DocumentQuery = NonNullable<
  paths["/documents"]["get"]["parameters"]["query"]
>;

export type DocumentPage =
  paths["/documents"]["get"]["responses"][200]["content"]["application/json"];

export type DocumentDetail =
  paths["/documents/{document_id}"]["get"]["responses"][200]["content"]["application/json"];

export type DocumentSummary = DocumentPage["items"][number];

export type DocumentSource = NonNullable<DocumentQuery["source"]>;

export type DocumentsResult =
  | { status: "ok"; data: DocumentPage }
  | { status: "invalid" }
  | { status: "error" };

export type DocumentDetailResult =
  | { status: "ok"; data: DocumentDetail }
  | { status: "not_found" }
  | { status: "error" };

export const DOCUMENT_SOURCES: readonly {
  value: DocumentSource;
  label: string;
}[] = [
  { value: "github", label: "GitHub" },
  { value: "hackernews", label: "Hacker News" },
  { value: "hf_daily_papers", label: "HF Daily Papers" },
  { value: "arxiv", label: "arXiv" },
  { value: "hf_hub", label: "HF Hub" },
  { value: "blog", label: "Engineering Blogs" },
];

export const SOURCE_LABELS: Record<DocumentSource, string> = {
  github: "GitHub",
  hackernews: "Hacker News",
  hf_daily_papers: "HF Daily Papers",
  arxiv: "arXiv",
  hf_hub: "HF Hub",
  blog: "Engineering Blogs",
};

export const TYPE_LABELS: Record<DocumentSummary["type"], string> = {
  repo: "Repository",
  paper: "Paper",
  story: "Story",
  link: "Link",
  model: "Model",
  dataset: "Dataset",
  article: "Article",
};

const VALID_SOURCES = new Set<string>(DOCUMENT_SOURCES.map((s) => s.value));
const DEFAULT_TIMEOUT_MS = 5000;
const DOCUMENT_ID_PATTERN = /^[1-9]\d{0,18}$/;

function isDocumentSource(value: string): value is DocumentSource {
  return VALID_SOURCES.has(value);
}

function isDocumentPage(value: unknown): value is DocumentPage {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return (
    Array.isArray(candidate.items) &&
    typeof candidate.total === "number" &&
    Number.isFinite(candidate.total) &&
    typeof candidate.page === "number" &&
    Number.isFinite(candidate.page) &&
    typeof candidate.page_size === "number" &&
    Number.isFinite(candidate.page_size)
  );
}

function isDocumentDetail(value: unknown): value is DocumentDetail {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.id === "number" &&
    Number.isFinite(candidate.id) &&
    Array.isArray(candidate.records) &&
    Array.isArray(candidate.relations)
  );
}

export function firstTrimmed(
  value: string | string[] | undefined,
): string | undefined {
  const raw = Array.isArray(value) ? value[0] : value;
  if (typeof raw !== "string") {
    return undefined;
  }
  const trimmed = raw.trim();
  return trimmed === "" ? undefined : trimmed;
}

export function parseDocumentQuery(
  searchParams: Record<string, string | string[] | undefined>,
): DocumentQuery {
  const query: DocumentQuery = {};

  const q = firstTrimmed(searchParams.q);
  if (q !== undefined) {
    query.q = q;
  }

  const source = firstTrimmed(searchParams.source);
  if (source !== undefined && isDocumentSource(source)) {
    query.source = source;
  }

  const topic = firstTrimmed(searchParams.topic);
  if (topic !== undefined) {
    query.topic = topic;
  }

  const publishedFrom = firstTrimmed(searchParams.published_from);
  if (publishedFrom !== undefined) {
    query.published_from = publishedFrom;
  }

  const publishedTo = firstTrimmed(searchParams.published_to);
  if (publishedTo !== undefined) {
    query.published_to = publishedTo;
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

export async function fetchDocuments(
  query: DocumentQuery,
  apiUrl = process.env.API_URL || DEFAULT_API_URL,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<DocumentsResult> {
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
    ? `${baseUrl}/documents?${queryString}`
    : `${baseUrl}/documents`;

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
    if (!isDocumentPage(body)) {
      return { status: "error" };
    }

    return { status: "ok", data: body };
  } catch {
    return { status: "error" };
  }
}

export async function fetchDocument(
  id: string,
  apiUrl = process.env.API_URL || DEFAULT_API_URL,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<DocumentDetailResult> {
  if (!DOCUMENT_ID_PATTERN.test(id)) {
    return { status: "not_found" };
  }

  const baseUrl = apiUrl.replace(/\/+$/, "");
  const url = `${baseUrl}/documents/${id}`;

  try {
    const response = await fetch(url, {
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });

    if (response.status === 404 || response.status === 422) {
      return { status: "not_found" };
    }

    if (!response.ok) {
      return { status: "error" };
    }

    const body: unknown = await response.json();
    if (!isDocumentDetail(body)) {
      return { status: "error" };
    }

    return { status: "ok", data: body };
  } catch {
    return { status: "error" };
  }
}

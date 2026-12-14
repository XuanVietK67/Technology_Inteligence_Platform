import type { components } from "../src/lib/api/schema";

type Schemas = components["schemas"];
export type DocumentSummary = Schemas["DocumentSummary"];
export type DocumentDetail = Schemas["DocumentDetail"];
export type TrendingItem = Schemas["TrendingItem"];
export type TrendingSignal = Schemas["TrendingSignal"];
export type HealthResponse = Schemas["HealthResponse"];

export const PAGE_SIZE = 20;
export const DOCUMENT_COUNT = 45;
export const TRENDING_COUNT = 25;
/** Id of the document whose detail page has Sources and every relation kind. */
export const DETAIL_ID = 1;

const TYPES: DocumentSummary["type"][] = [
  "repo",
  "paper",
  "story",
  "model",
  "article",
];

const SOURCES_BY_TYPE: Record<
  DocumentSummary["type"],
  DocumentSummary["sources"]
> = {
  repo: ["github"],
  paper: ["hf_daily_papers", "arxiv"],
  story: ["hackernews"],
  link: ["hackernews"],
  model: ["hf_hub"],
  dataset: ["hf_hub"],
  article: ["blog"],
};

const TOPICS = ["llm", "agents", "rust", "databases", "security"];

const LONG_TITLE =
  "A deliberately very long document title that keeps going well past eighty characters to check wrapping";

export function makeSummary(id: number): DocumentSummary {
  const type = TYPES[(id - 1) % TYPES.length]!;
  const title =
    id % 4 === 1
      ? `${LONG_TITLE} (#${id})`
      : `Document number ${id} about ${TOPICS[id % TOPICS.length]}`;
  const day = String(((id - 1) % 28) + 1).padStart(2, "0");
  return {
    id,
    type,
    title,
    description:
      id % 3 === 0
        ? null
        : `Short description for document ${id}, written to look like a real summary.`,
    canonical_url: `https://example.com/documents/${id}`,
    topics: [TOPICS[id % TOPICS.length]!, TOPICS[(id + 2) % TOPICS.length]!],
    published_at: id % 11 === 0 ? null : `2026-12-${day}T12:00:00Z`,
    sources: SOURCES_BY_TYPE[type],
  };
}

export const documents: DocumentSummary[] = Array.from(
  { length: DOCUMENT_COUNT },
  (_, i) => makeSummary(i + 1),
);

const detailBase = documents[DETAIL_ID - 1]!;

export const detail: DocumentDetail = {
  ...detailBase,
  type: "paper",
  sources: ["hf_daily_papers", "arxiv", "hackernews"],
  records: [
    {
      id: 101,
      source: "hf_daily_papers",
      external_id: "2612.00001",
      source_url: "https://huggingface.co/papers/2612.00001",
      metrics: { upvotes: 321 },
      first_seen_at: "2026-12-01T00:00:00Z",
      last_seen_at: "2026-12-13T00:00:00Z",
    },
    {
      id: 102,
      source: "arxiv",
      external_id: "2612.00001",
      source_url: "https://arxiv.org/abs/2612.00001",
      metrics: {},
      first_seen_at: "2026-12-01T00:00:00Z",
      last_seen_at: "2026-12-13T00:00:00Z",
    },
    {
      id: 103,
      source: "hackernews",
      external_id: "4242",
      source_url: "https://news.ycombinator.com/item?id=4242",
      metrics: { comments: 87, points: 1234 },
      first_seen_at: "2026-12-02T00:00:00Z",
      last_seen_at: "2026-12-13T00:00:00Z",
    },
  ],
  relations: [
    {
      relation_type: "has_code",
      direction: "outgoing",
      confidence: 0.95,
      document: documents[1]!,
    },
    {
      relation_type: "cites",
      direction: "incoming",
      confidence: 1,
      document: documents[2]!,
    },
    {
      relation_type: "mentions",
      direction: "outgoing",
      confidence: 0.8,
      document: documents[3]!,
    },
  ],
};

function signalsFor(id: number): TrendingSignal[] {
  const doc = documents[id - 1]!;
  return doc.sources.map((source): TrendingSignal => {
    switch (source) {
      case "github":
        return { source, metric: "stars", delta: 1000 + id * 37, percentile: 0.9 };
      case "hackernews":
        return { source, metric: "points", delta: 50 + id, percentile: 0.8 };
      case "hf_hub":
        return { source, metric: "likes", delta: id % 5 === 0 ? 1 : 12 + id, percentile: 0.7 };
      default:
        return { source: "hf_daily_papers", metric: "upvotes", delta: 20 + id, percentile: 0.6 };
    }
  });
}

/** Sorted by score, highest first, as the API returns it. */
export const trending: TrendingItem[] = Array.from(
  { length: TRENDING_COUNT },
  (_, i) => {
    const id = i + 1;
    return {
      ...documents[id - 1]!,
      score: Math.round((10 - id * 0.35) * 100) / 100,
      signals: signalsFor(id),
    };
  },
).filter((item) => item.signals.length > 0);

export const health: HealthResponse = { status: "ok" };

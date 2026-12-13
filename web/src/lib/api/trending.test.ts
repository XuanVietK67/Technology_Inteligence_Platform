import { afterEach, describe, expect, it, vi } from "vitest";
import {
  fetchTrending,
  parseTrendingQuery,
  TRENDING_SOURCES,
  TRENDING_WINDOWS,
  type TrendingPage,
} from "@/lib/api/trending";

const page: TrendingPage = {
  window: "24h",
  items: [
    {
      id: 1,
      type: "repo",
      title: "Repo",
      description: null,
      canonical_url: "https://example.com/repo",
      topics: ["llm"],
      published_at: "2026-01-01T12:00:00Z",
      sources: ["github"],
      score: 1.5,
      signals: [
        { source: "github", metric: "stars", delta: 120, percentile: 1 },
      ],
    },
  ],
  total: 1,
  page: 1,
  page_size: 20,
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("TRENDING_WINDOWS and TRENDING_SOURCES", () => {
  it("lists the two windows with their labels", () => {
    expect(TRENDING_WINDOWS).toEqual([
      { value: "24h", label: "Last 24 hours" },
      { value: "7d", label: "Last 7 days" },
    ]);
  });

  it("lists the four sources with their labels, HF Hub last, without arxiv", () => {
    expect(TRENDING_SOURCES).toEqual([
      { value: "github", label: "GitHub" },
      { value: "hackernews", label: "Hacker News" },
      { value: "hf_daily_papers", label: "HF Daily Papers" },
      { value: "hf_hub", label: "HF Hub" },
    ]);
  });
});

describe("fetchTrending", () => {
  it("requests /trending with no params when the query is empty", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchTrending({}, "http://localhost:8000");

    expect(fetchMock.mock.calls[0]?.[0]).toBe("http://localhost:8000/trending");
  });

  it("sends only defined, non-empty params", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchTrending(
      { window: "7d", source: "github", topic: "", page: 1 },
      "http://localhost:8000",
    );

    const url = new URL(String(fetchMock.mock.calls[0]?.[0]));
    expect(url.origin + url.pathname).toBe("http://localhost:8000/trending");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      window: "7d",
      source: "github",
      page: "1",
    });
  });

  it("does not send a window when the query has none", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchTrending({ topic: "llm" }, "http://localhost:8000");

    const url = new URL(String(fetchMock.mock.calls[0]?.[0]));
    expect(Object.fromEntries(url.searchParams)).toEqual({ topic: "llm" });
  });

  it("strips the trailing slash of the base URL", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchTrending({ page: 2 }, "http://localhost:8000/");

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "http://localhost:8000/trending?page=2",
    );
  });

  it("calls fetch with cache no-store", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchTrending({}, "http://localhost:8000");

    expect(fetchMock.mock.calls[0]?.[1]).toEqual(
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("returns ok with data on 200", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(page)));

    await expect(
      fetchTrending({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "ok", data: page });
  });

  it("returns invalid on 422", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "bad" }, 422)),
    );

    await expect(
      fetchTrending({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "invalid" });
  });

  it("returns error on 500", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "boom" }, 500)),
    );

    await expect(
      fetchTrending({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });

  it("returns error on network error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("fetch failed")),
    );

    await expect(
      fetchTrending({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });

  it.each([
    ["not an object", "oops"],
    ["items is not an array", { ...page, items: "x" }],
    ["items is missing", { total: 0, page: 1, page_size: 20 }],
    ["total is not a number", { ...page, total: "1" }],
    ["page is missing", { items: [], total: 0, page_size: 20 }],
    ["page_size is not a number", { ...page, page_size: null }],
  ])("returns error on malformed body (%s)", async (_name, body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(body)));

    await expect(
      fetchTrending({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });
});

describe("parseTrendingQuery", () => {
  it("returns an empty query for no params", () => {
    expect(parseTrendingQuery({})).toEqual({});
  });

  it.each(["24h", "7d"])("keeps valid window %s", (window) => {
    expect(parseTrendingQuery({ window })).toEqual({ window });
  });

  it.each(["30d", "1h", "", "24H"])("drops bad window %j", (window) => {
    expect(parseTrendingQuery({ window })).toEqual({});
  });

  it.each(["github", "hackernews", "hf_daily_papers", "hf_hub"])(
    "keeps valid source %s",
    (source) => {
      expect(parseTrendingQuery({ source })).toEqual({ source });
    },
  );

  it.each(["arxiv", "blog", "reddit", ""])("drops source %j", (source) => {
    expect(parseTrendingQuery({ source })).toEqual({});
  });

  it("trims the topic", () => {
    expect(parseTrendingQuery({ topic: "  llm  " })).toEqual({ topic: "llm" });
  });

  it("drops an empty or whitespace-only topic", () => {
    expect(parseTrendingQuery({ topic: "   " })).toEqual({});
    expect(parseTrendingQuery({ topic: "" })).toEqual({});
  });

  it("takes the first element of an array value", () => {
    expect(parseTrendingQuery({ window: ["7d", "24h"] })).toEqual({
      window: "7d",
    });
  });

  it("parses page '2' to the number 2", () => {
    expect(parseTrendingQuery({ page: "2" })).toEqual({ page: 2 });
  });

  it.each(["0", "abc", "1.5", "-1", ""])("drops page %j", (value) => {
    expect(parseTrendingQuery({ page: value })).toEqual({});
  });

  it("ignores page_size and unknown keys", () => {
    expect(
      parseTrendingQuery({ page_size: "50", foo: "bar", topic: "x" }),
    ).toEqual({ topic: "x" });
  });

  it("drops undefined values", () => {
    expect(parseTrendingQuery({ window: undefined })).toEqual({});
  });
});

describe("HF Hub signals (W1, W4)", () => {
  it("accepts a page with a model, source hf_hub and metric likes", async () => {
    const hfPage: TrendingPage = {
      ...page,
      items: [
        {
          ...page.items[0]!,
          id: 2,
          type: "model",
          sources: ["hf_hub"],
          signals: [
            { source: "hf_hub", metric: "likes", delta: 12, percentile: 1 },
          ],
        },
      ],
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(hfPage)));

    await expect(
      fetchTrending({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "ok", data: hfPage });
  });
});

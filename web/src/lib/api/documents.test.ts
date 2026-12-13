import { afterEach, describe, expect, it, vi } from "vitest";
import {
  fetchDocuments,
  parseDocumentQuery,
  type DocumentPage,
} from "@/lib/api/documents";

const page: DocumentPage = {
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

describe("fetchDocuments", () => {
  it("requests /documents with no params when the query is empty", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchDocuments({}, "http://localhost:8000");

    expect(fetchMock.mock.calls[0]?.[0]).toBe("http://localhost:8000/documents");
  });

  it("sends only defined, non-empty params, page=1 included", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchDocuments(
      {
        q: "rust",
        source: "github",
        topic: "",
        published_from: undefined,
        published_to: "2026-02-01",
        page: 1,
      },
      "http://localhost:8000",
    );

    const url = new URL(String(fetchMock.mock.calls[0]?.[0]));
    expect(url.origin + url.pathname).toBe("http://localhost:8000/documents");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      q: "rust",
      source: "github",
      published_to: "2026-02-01",
      page: "1",
    });
  });

  it("strips the trailing slash of the base URL", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchDocuments({ page: 2 }, "http://localhost:8000/");

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "http://localhost:8000/documents?page=2",
    );
  });

  it("calls fetch with cache no-store", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    vi.stubGlobal("fetch", fetchMock);

    await fetchDocuments({}, "http://localhost:8000");

    expect(fetchMock.mock.calls[0]?.[1]).toEqual(
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("returns ok with data on 200", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(page)));

    await expect(
      fetchDocuments({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "ok", data: page });
  });

  it("returns invalid on 422", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "bad" }, 422)),
    );

    await expect(
      fetchDocuments({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "invalid" });
  });

  it("returns error on 500", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "boom" }, 500)),
    );

    await expect(
      fetchDocuments({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });

  it("returns error on network error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("fetch failed")),
    );

    await expect(
      fetchDocuments({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });

  it("returns error on timeout", async () => {
    const fetchMock = vi.fn<typeof fetch>((_input, init) => {
      return new Promise<Response>((_, reject) => {
        const signal = init?.signal;
        if (!signal) {
          return;
        }
        if (signal.aborted) {
          reject(signal.reason);
          return;
        }
        signal.addEventListener("abort", () => reject(signal.reason), {
          once: true,
        });
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      fetchDocuments({}, "http://localhost:8000", 10),
    ).resolves.toEqual({ status: "error" });
    expect(fetchMock.mock.calls[0]?.[1]?.signal?.aborted).toBe(true);
  });

  it.each([
    ["not an object", "oops"],
    ["items is not an array", { ...page, items: "x" }],
    ["total is not a number", { ...page, total: "1" }],
    ["page is missing", { items: [], total: 0, page_size: 20 }],
    ["page_size is not a number", { ...page, page_size: null }],
  ])("returns error on malformed body (%s)", async (_name, body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(body)));

    await expect(
      fetchDocuments({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });

  it("returns error when the 200 body is not JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("<html>", { status: 200 })),
    );

    await expect(
      fetchDocuments({}, "http://localhost:8000"),
    ).resolves.toEqual({ status: "error" });
  });
});

describe("parseDocumentQuery", () => {
  it("returns an empty query for no params", () => {
    expect(parseDocumentQuery({})).toEqual({});
  });

  it("takes the first element of an array value", () => {
    expect(parseDocumentQuery({ q: ["first", "second"] })).toEqual({
      q: "first",
    });
  });

  it("trims strings", () => {
    expect(parseDocumentQuery({ q: "  rust  ", topic: " llm " })).toEqual({
      q: "rust",
      topic: "llm",
    });
  });

  it("drops empty and whitespace-only strings", () => {
    expect(
      parseDocumentQuery({ q: "", topic: "   ", published_from: "" }),
    ).toEqual({});
  });

  it("drops undefined values", () => {
    expect(parseDocumentQuery({ q: undefined })).toEqual({});
  });

  it.each(["github", "hackernews", "hf_daily_papers", "arxiv"])(
    "keeps valid source %s",
    (source) => {
      expect(parseDocumentQuery({ source })).toEqual({ source });
    },
  );

  it("drops a bad source", () => {
    expect(parseDocumentQuery({ source: "reddit" })).toEqual({});
  });

  it("parses page '2' to the number 2", () => {
    expect(parseDocumentQuery({ page: "2" })).toEqual({ page: 2 });
  });

  it.each(["0", "abc", "1.5", "-1", ""])("drops page %j", (value) => {
    expect(parseDocumentQuery({ page: value })).toEqual({});
  });

  it("ignores page_size and unknown keys", () => {
    expect(
      parseDocumentQuery({ page_size: "50", foo: "bar", q: "x" }),
    ).toEqual({ q: "x" });
  });

  it("keeps dates as strings without validating them", () => {
    expect(
      parseDocumentQuery({
        published_from: "2026-01-01",
        published_to: "not-a-date",
      }),
    ).toEqual({ published_from: "2026-01-01", published_to: "not-a-date" });
  });
});

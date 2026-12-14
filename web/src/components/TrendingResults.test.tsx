import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TrendingResults } from "@/components/TrendingResults";
import type {
  TrendingItem,
  TrendingPage,
  TrendingQuery,
  TrendingResult,
} from "@/lib/api/trending";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));

function makeItem(overrides: Partial<TrendingItem> = {}): TrendingItem {
  return {
    id: 1,
    type: "repo",
    title: "Awesome repo",
    description: "A description",
    canonical_url: "https://example.com/awesome",
    topics: ["llm"],
    published_at: "2026-12-13T12:00:00Z",
    sources: ["github"],
    score: 1.5,
    signals: [{ source: "github", metric: "stars", delta: 1234, percentile: 1 }],
    ...overrides,
  };
}

function ok(
  items: TrendingItem[],
  extra: Partial<Omit<TrendingPage, "items">> = {},
): TrendingResult {
  return {
    status: "ok",
    data: {
      window: "24h",
      items,
      total: items.length,
      page: 1,
      page_size: 20,
      ...extra,
    },
  };
}

function bodyRows() {
  const table = screen.getByRole("table", { name: "Trending documents" });
  return within(table).getAllByRole("row").slice(1);
}

describe("TrendingResults", () => {
  beforeEach(() => {
    router.refresh.mockClear();
  });

  it("renders a table named Trending documents with its columns", () => {
    render(<TrendingResults result={ok([makeItem()])} query={{}} />);
    const table = screen.getByRole("table", { name: "Trending documents" });

    for (const name of [
      "Title",
      "Score",
      "Signals",
      "Type",
      "Sources",
      "Published",
    ]) {
      expect(
        within(table).getByRole("columnheader", { name }),
      ).toBeInTheDocument();
    }
  });

  it("adds a Details link to /documents/<id> in each row; the title stays external", () => {
    render(
      <TrendingResults
        result={ok([
          makeItem({
            id: 5,
            title: "First",
            canonical_url: "https://example.com/first",
          }),
          makeItem({
            id: 9,
            title: "Second",
            canonical_url: "https://example.com/second",
          }),
        ])}
        query={{}}
      />,
    );
    const rows = bodyRows();

    expect(rows).toHaveLength(2);
    expect(
      within(rows[0]!).getByRole("link", { name: "Details" }),
    ).toHaveAttribute("href", "/documents/5");
    expect(
      within(rows[1]!).getByRole("link", { name: "Details" }),
    ).toHaveAttribute("href", "/documents/9");
    expect(
      within(rows[0]!).getByRole("link", { name: "First" }),
    ).toHaveAttribute("href", "https://example.com/first");
    expect(
      within(rows[1]!).getByRole("link", { name: "Second" }),
    ).toHaveAttribute("href", "https://example.com/second");
  });

  it("keeps the API order of the items (sorted by score)", () => {
    render(
      <TrendingResults
        result={ok([
          makeItem({ id: 1, title: "Top", score: 9.5 }),
          makeItem({ id: 2, title: "Middle", score: 4 }),
          makeItem({ id: 3, title: "Low", score: 0.25 }),
        ])}
        query={{}}
      />,
    );

    expect(
      bodyRows().map((r) => within(r).getAllByRole("link")[0]?.textContent),
    ).toEqual(["Top", "Middle", "Low"]);
  });

  it("shows 'N results' for several results", () => {
    render(
      <TrendingResults result={ok([makeItem()], { total: 42 })} query={{}} />,
    );
    expect(screen.getByText("42 results")).toBeInTheDocument();
  });

  it("shows '1 result' when total is 1", () => {
    render(<TrendingResults result={ok([makeItem()])} query={{}} />);
    expect(screen.getByText("1 result")).toBeInTheDocument();
  });

  it("shows '0 results', the empty state with a Clear filters action and no pagination when empty", () => {
    render(<TrendingResults result={ok([])} query={{}} />);

    expect(screen.getByText("0 results")).toBeInTheDocument();
    expect(
      screen.getByText("No trending documents for these filters"),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
      "href",
      "/trending",
    );
    expect(
      screen.queryByRole("navigation", { name: "Pagination" }),
    ).not.toBeInTheDocument();
  });

  it("renders the title as an external link with target and rel", () => {
    render(<TrendingResults result={ok([makeItem()])} query={{}} />);
    const link = screen.getByRole("link", { name: "Awesome repo" });

    expect(link).toHaveAttribute("href", "https://example.com/awesome");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noreferrer");
  });

  it("renders the description when present", () => {
    render(<TrendingResults result={ok([makeItem()])} query={{}} />);
    expect(screen.getByText("A description")).toBeInTheDocument();
  });

  it("shows the date in en-US inside a time element with the UTC date", () => {
    const { container } = render(
      <TrendingResults
        result={ok([makeItem({ published_at: "2026-12-13T12:00:00Z" })])}
        query={{}}
      />,
    );
    const time = container.querySelector("time");

    expect(time?.textContent).toBe("12/13/2026");
    expect(time).toHaveAttribute("datetime", "2026-12-13");
  });

  it("uses the UTC day for an offset timestamp", () => {
    const { container } = render(
      <TrendingResults
        result={ok([makeItem({ published_at: "2026-01-01T23:30:00-05:00" })])}
        query={{}}
      />,
    );
    const time = container.querySelector("time");

    expect(time?.textContent).toBe("01/02/2026");
    expect(time).toHaveAttribute("datetime", "2026-01-02");
  });

  it("shows no date when published_at is null", () => {
    const { container } = render(
      <TrendingResults
        result={ok([makeItem({ published_at: null })])}
        query={{}}
      />,
    );

    expect(container.querySelector("time")).toBeNull();
    expect(container.textContent).not.toMatch(/\d{2}\/\d{2}\/\d{4}/);
  });

  it("shows the score with two decimals", () => {
    render(<TrendingResults result={ok([makeItem()])} query={{}} />);
    expect(screen.getByText("1.50")).toBeInTheDocument();
  });

  it("rounds the score to two decimals", () => {
    render(
      <TrendingResults
        result={ok([makeItem({ score: 12.3456 })])}
        query={{}}
      />,
    );
    expect(screen.getByText("12.35")).toBeInTheDocument();
  });

  it("shows one line per signal with a thousands separator", () => {
    render(
      <TrendingResults
        result={ok([
          makeItem({
            sources: ["github", "hackernews"],
            signals: [
              { source: "github", metric: "stars", delta: 1234, percentile: 1 },
              {
                source: "hackernews",
                metric: "points",
                delta: 50,
                percentile: 0.5,
              },
            ],
          }),
        ])}
        query={{}}
      />,
    );

    expect(screen.getByText("+1,234 stars on GitHub")).toBeInTheDocument();
    expect(screen.getByText("+50 points on Hacker News")).toBeInTheDocument();
  });

  it("uses the singular form when delta is 1", () => {
    render(
      <TrendingResults
        result={ok([
          makeItem({
            sources: ["github", "hackernews", "hf_daily_papers"],
            signals: [
              { source: "github", metric: "stars", delta: 1, percentile: 1 },
              {
                source: "hackernews",
                metric: "points",
                delta: 1,
                percentile: 1,
              },
              {
                source: "hf_daily_papers",
                metric: "upvotes",
                delta: 1,
                percentile: 1,
              },
            ],
          }),
        ])}
        query={{}}
      />,
    );

    expect(screen.getByText("+1 star on GitHub")).toBeInTheDocument();
    expect(screen.getByText("+1 point on Hacker News")).toBeInTheDocument();
    expect(screen.getByText("+1 upvote on HF Daily Papers")).toBeInTheDocument();
  });

  it("links each topic to /trending with the window of the result and no source", () => {
    render(
      <TrendingResults
        result={ok([makeItem({ topics: ["llm", "c++ & rust"] })], {
          window: "7d",
        })}
        query={{ window: "7d", source: "github", topic: "x" }}
      />,
    );

    expect(screen.getByRole("link", { name: "llm" })).toHaveAttribute(
      "href",
      "/trending?window=7d&topic=llm",
    );
    expect(screen.getByRole("link", { name: "c++ & rust" })).toHaveAttribute(
      "href",
      "/trending?window=7d&topic=c%2B%2B+%26+rust",
    );
  });

  it("shows the invalid-filters alert and a Clear filters link on status invalid", () => {
    render(<TrendingResults result={{ status: "invalid" }} query={{}} />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Invalid filters. Check them and try again.",
    );
    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
      "href",
      "/trending",
    );
  });

  it("shows the load-error alert on status error, with a Try again button that refreshes", () => {
    render(<TrendingResults result={{ status: "error" }} query={{}} />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Could not load trending documents.",
    );
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "Pagination" }),
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  describe("pagination", () => {
    const query: TrendingQuery = {
      window: "7d",
      source: "github",
      topic: "llm",
    };

    function renderPage(
      page: number,
      total = 50,
      q: TrendingQuery = { ...query, page },
    ) {
      render(
        <TrendingResults
          result={ok([makeItem()], {
            window: "7d",
            page,
            total,
            page_size: 20,
          })}
          query={q}
        />,
      );
      return screen.getByRole("navigation", { name: "Pagination" });
    }

    function paramsOf(link: HTMLElement) {
      const href = link.getAttribute("href") ?? "";
      const url = new URL(href, "http://localhost");
      return {
        path: url.pathname,
        params: Object.fromEntries(url.searchParams),
      };
    }

    it("shows 'Page 2 of 3' and both links keep the filters", () => {
      const nav = renderPage(2);

      expect(within(nav).getByText("Page 2 of 3")).toBeInTheDocument();

      const next = paramsOf(within(nav).getByRole("link", { name: "Next" }));
      expect(next.path).toBe("/trending");
      expect(next.params).toEqual({
        window: "7d",
        source: "github",
        topic: "llm",
        page: "3",
      });

      const prev = paramsOf(
        within(nav).getByRole("link", { name: "Previous" }),
      );
      expect(prev.path).toBe("/trending");
      expect(prev.params).toEqual({
        window: "7d",
        source: "github",
        topic: "llm",
      });
    });

    it("omits page from the link to page 1", () => {
      const nav = renderPage(2);
      const prev = within(nav).getByRole("link", { name: "Previous" });

      expect(prev.getAttribute("href")).not.toContain("page=");
    });

    it("links to /trending with no params when no filter is set", () => {
      const nav = renderPage(2, 50, { page: 2 });
      const prev = within(nav).getByRole("link", { name: "Previous" });

      expect(prev.getAttribute("href")).toBe("/trending");
    });

    it("hides Previous on page 1", () => {
      const nav = renderPage(1);

      expect(
        within(nav).queryByRole("link", { name: "Previous" }),
      ).not.toBeInTheDocument();
      const next = paramsOf(within(nav).getByRole("link", { name: "Next" }));
      expect(next.params.page).toBe("2");
    });

    it("hides Next on the last page", () => {
      const nav = renderPage(3);

      expect(
        within(nav).queryByRole("link", { name: "Next" }),
      ).not.toBeInTheDocument();
      const prev = paramsOf(
        within(nav).getByRole("link", { name: "Previous" }),
      );
      expect(prev.params.page).toBe("2");
    });

    it("omits missing filters from pagination links", () => {
      const nav = renderPage(1, 50, { window: "24h" });
      const next = paramsOf(within(nav).getByRole("link", { name: "Next" }));

      expect(next.params).toEqual({ window: "24h", page: "2" });
    });

    it("shows Page 1 of 1 and no links for a single page", () => {
      const nav = renderPage(1, 5);

      expect(within(nav).getByText("Page 1 of 1")).toBeInTheDocument();
      expect(within(nav).queryByRole("link")).not.toBeInTheDocument();
    });
  });

  describe("type badge and HF Hub (W2, W4)", () => {
    const hfSignal = (delta: number) =>
      ({
        source: "hf_hub",
        metric: "likes",
        delta,
        percentile: 1,
      }) as const;

    it.each([
      ["repo", "Repository"],
      ["paper", "Paper"],
      ["model", "Model"],
      ["dataset", "Dataset"],
      ["article", "Article"],
    ] as const)("shows a %s row with the type badge %s", (type, label) => {
      render(<TrendingResults result={ok([makeItem({ type })])} query={{}} />);
      expect(within(bodyRows()[0]!).getByText(label)).toBeInTheDocument();
    });

    it("puts the type badge before the source badges", () => {
      render(
        <TrendingResults
          result={ok([
            makeItem({
              type: "dataset",
              sources: ["hf_hub"],
              signals: [hfSignal(12)],
            }),
          ])}
          query={{}}
        />,
      );
      const badge = screen.getByText("Dataset");
      const chip = within(bodyRows()[0]!).getByText("HF Hub");

      expect(
        badge.compareDocumentPosition(chip) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    });

    it("shows the likes signal as '+12 likes on HF Hub'", () => {
      render(
        <TrendingResults
          result={ok([
            makeItem({
              type: "model",
              sources: ["hf_hub"],
              signals: [hfSignal(12)],
            }),
          ])}
          query={{}}
        />,
      );
      expect(screen.getByText("+12 likes on HF Hub")).toBeInTheDocument();
    });

    it("uses the singular '+1 like on HF Hub' when delta is 1", () => {
      render(
        <TrendingResults
          result={ok([
            makeItem({
              type: "model",
              sources: ["hf_hub"],
              signals: [hfSignal(1)],
            }),
          ])}
          query={{}}
        />,
      );
      expect(screen.getByText("+1 like on HF Hub")).toBeInTheDocument();
    });
  });
});

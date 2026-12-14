import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DocumentResults } from "@/components/DocumentResults";
import type {
  DocumentPage,
  DocumentQuery,
  DocumentsResult,
} from "@/lib/api/documents";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));

type Item = DocumentPage["items"][number];

function makeItem(overrides: Partial<Item> = {}): Item {
  return {
    id: 1,
    type: "repo",
    title: "Awesome repo",
    description: "A description",
    canonical_url: "https://example.com/awesome",
    topics: ["llm"],
    published_at: "2026-12-13T12:00:00Z",
    sources: ["github"],
    ...overrides,
  };
}

function ok(
  items: Item[],
  extra: Partial<Omit<DocumentPage, "items">> = {},
): DocumentsResult {
  return {
    status: "ok",
    data: {
      items,
      total: items.length,
      page: 1,
      page_size: 20,
      ...extra,
    },
  };
}

function bodyRows() {
  const table = screen.getByRole("table", { name: "Documents" });
  return within(table).getAllByRole("row").slice(1);
}

describe("DocumentResults", () => {
  beforeEach(() => {
    router.refresh.mockClear();
  });

  it("renders a table named Documents with Title, Type, Sources and Published columns", () => {
    render(<DocumentResults result={ok([makeItem()])} query={{}} />);
    const table = screen.getByRole("table", { name: "Documents" });

    for (const name of ["Title", "Type", "Sources", "Published"]) {
      expect(
        within(table).getByRole("columnheader", { name }),
      ).toBeInTheDocument();
    }
  });

  it("adds a Details link to /documents/<id> in each row; the title stays external", () => {
    render(
      <DocumentResults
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

  it("keeps the API order of the items", () => {
    render(
      <DocumentResults
        result={ok([
          makeItem({ id: 1, title: "Alpha" }),
          makeItem({ id: 2, title: "Beta" }),
          makeItem({ id: 3, title: "Gamma" }),
        ])}
        query={{}}
      />,
    );

    expect(
      bodyRows().map((r) => within(r).getAllByRole("link")[0]?.textContent),
    ).toEqual(["Alpha", "Beta", "Gamma"]);
  });

  it("shows 'N results' for several results", () => {
    render(
      <DocumentResults result={ok([makeItem()], { total: 42 })} query={{}} />,
    );
    expect(screen.getByText("42 results")).toBeInTheDocument();
  });

  it("shows '1 result' when total is 1", () => {
    render(<DocumentResults result={ok([makeItem()])} query={{}} />);
    expect(screen.getByText("1 result")).toBeInTheDocument();
  });

  it("shows '0 results', the empty state with a Clear filters action and no pagination when empty", () => {
    render(<DocumentResults result={ok([])} query={{ q: "zzz" }} />);

    expect(screen.getByText("0 results")).toBeInTheDocument();
    expect(
      screen.getByText("No documents match these filters"),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
      "href",
      "/documents",
    );
    expect(
      screen.queryByRole("navigation", { name: "Pagination" }),
    ).not.toBeInTheDocument();
  });

  it("renders the title as an external link with target and rel", () => {
    render(<DocumentResults result={ok([makeItem()])} query={{}} />);
    const link = screen.getByRole("link", { name: "Awesome repo" });

    expect(link).toHaveAttribute("href", "https://example.com/awesome");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noreferrer");
  });

  it("renders the description when present", () => {
    render(<DocumentResults result={ok([makeItem()])} query={{}} />);
    expect(screen.getByText("A description")).toBeInTheDocument();
  });

  it("shows each source by its label", () => {
    render(
      <DocumentResults
        result={ok([
          makeItem({
            sources: ["github", "hackernews", "hf_daily_papers", "arxiv"],
          }),
        ])}
        query={{}}
      />,
    );

    for (const label of ["GitHub", "Hacker News", "HF Daily Papers", "arXiv"]) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
  });

  it("shows the date in en-US inside a time element with the UTC date", () => {
    const { container } = render(
      <DocumentResults
        result={ok([makeItem({ published_at: "2026-12-13T12:00:00Z" })])}
        query={{}}
      />,
    );
    const time = container.querySelector("time");

    expect(time).not.toBeNull();
    expect(time?.textContent).toBe("12/13/2026");
    expect(time).toHaveAttribute("datetime", "2026-12-13");
  });

  it("uses the UTC day for an offset timestamp", () => {
    const { container } = render(
      <DocumentResults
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
      <DocumentResults
        result={ok([makeItem({ published_at: null })])}
        query={{}}
      />,
    );

    expect(container.querySelector("time")).toBeNull();
    expect(container.textContent).not.toMatch(/\d{2}\/\d{2}\/\d{4}/);
  });

  it("links each topic to /documents?topic=<encoded>", () => {
    render(
      <DocumentResults
        result={ok([makeItem({ topics: ["llm", "c++ & rust"] })])}
        query={{}}
      />,
    );

    expect(screen.getByRole("link", { name: "llm" })).toHaveAttribute(
      "href",
      "/documents?topic=llm",
    );
    expect(screen.getByRole("link", { name: "c++ & rust" })).toHaveAttribute(
      "href",
      "/documents?topic=c%2B%2B+%26+rust",
    );
  });

  it("shows the invalid-filters alert and a Clear filters link on status invalid", () => {
    render(<DocumentResults result={{ status: "invalid" }} query={{}} />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Invalid filters. Check the dates and try again.",
    );
    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
      "href",
      "/documents",
    );
    expect(
      screen.queryByRole("navigation", { name: "Pagination" }),
    ).not.toBeInTheDocument();
  });

  it("shows the load-error alert on status error, with a Try again button that refreshes", () => {
    render(<DocumentResults result={{ status: "error" }} query={{}} />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Could not load documents.",
    );
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "Pagination" }),
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  describe("pagination", () => {
    const query: DocumentQuery = {
      q: "rust",
      source: "github",
      topic: "llm",
      published_from: "2026-01-01",
      published_to: "2026-02-01",
    };

    function renderPage(page: number, total = 50) {
      render(
        <DocumentResults
          result={ok([makeItem()], { page, total, page_size: 20 })}
          query={{ ...query, page }}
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
      expect(next.path).toBe("/documents");
      expect(next.params).toEqual({
        q: "rust",
        source: "github",
        topic: "llm",
        published_from: "2026-01-01",
        published_to: "2026-02-01",
        page: "3",
      });

      const prev = paramsOf(
        within(nav).getByRole("link", { name: "Previous" }),
      );
      expect(prev.path).toBe("/documents");
      expect(prev.params).toEqual({
        q: "rust",
        source: "github",
        topic: "llm",
        published_from: "2026-01-01",
        published_to: "2026-02-01",
      });
    });

    it("omits page from the link to page 1", () => {
      const nav = renderPage(2);
      const prev = within(nav).getByRole("link", { name: "Previous" });

      expect(prev.getAttribute("href")).not.toContain("page=");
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

    it("omits empty filters from pagination links", () => {
      render(
        <DocumentResults
          result={ok([makeItem()], { page: 1, total: 50, page_size: 20 })}
          query={{ q: "rust" }}
        />,
      );
      const nav = screen.getByRole("navigation", { name: "Pagination" });
      const next = paramsOf(within(nav).getByRole("link", { name: "Next" }));

      expect(next.params).toEqual({ q: "rust", page: "2" });
    });

    it("shows Page 1 of 1 and no links for a single page", () => {
      const nav = renderPage(1, 5);

      expect(within(nav).getByText("Page 1 of 1")).toBeInTheDocument();
      expect(within(nav).queryByRole("link")).not.toBeInTheDocument();
    });
  });

  describe("type badge (W2)", () => {
    it.each([
      ["repo", "Repository"],
      ["paper", "Paper"],
      ["story", "Story"],
      ["link", "Link"],
      ["model", "Model"],
      ["dataset", "Dataset"],
      ["article", "Article"],
    ] as const)("shows a %s row with the type badge %s", (type, label) => {
      render(<DocumentResults result={ok([makeItem({ type })])} query={{}} />);
      const row = bodyRows()[0]!;

      expect(within(row).getByText(label)).toBeInTheDocument();
    });

    it("puts the type badge before the source badges", () => {
      render(
        <DocumentResults
          result={ok([makeItem({ type: "model", sources: ["hf_hub"] })])}
          query={{}}
        />,
      );
      const badge = screen.getByText("Model");
      const chip = screen.getByText("HF Hub");

      expect(
        badge.compareDocumentPosition(chip) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    });

    it("puts the Article badge before the Engineering Blogs badge", () => {
      render(
        <DocumentResults
          result={ok([makeItem({ type: "article", sources: ["blog"] })])}
          query={{}}
        />,
      );
      const badge = screen.getByText("Article");
      const chip = screen.getByText("Engineering Blogs");

      expect(
        badge.compareDocumentPosition(chip) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    });
  });
});

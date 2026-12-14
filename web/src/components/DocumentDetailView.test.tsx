import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DocumentDetailView } from "@/components/DocumentDetailView";
import {
  SOURCE_LABELS,
  type DocumentDetail,
  type DocumentDetailResult,
} from "@/lib/api/documents";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));

type SourceRecord = DocumentDetail["records"][number];
type Relation = DocumentDetail["relations"][number];

function makeRecord(overrides: Partial<SourceRecord> = {}): SourceRecord {
  return {
    id: 1,
    source: "github",
    external_id: "a/b",
    source_url: "https://github.com/a/b",
    metrics: {},
    first_seen_at: "2026-01-01T00:00:00Z",
    last_seen_at: "2026-01-02T00:00:00Z",
    ...overrides,
  };
}

function makeRelation(overrides: Partial<Relation> = {}): Relation {
  return {
    relation_type: "has_code",
    direction: "outgoing",
    confidence: 0.9,
    document: {
      id: 2,
      type: "repo",
      title: "Related repo",
      description: null,
      canonical_url: "https://github.com/x/y",
      topics: [],
      published_at: null,
      sources: ["github"],
    },
    ...overrides,
  };
}

function makeDoc(overrides: Partial<DocumentDetail> = {}): DocumentDetail {
  return {
    id: 1,
    type: "repo",
    title: "Awesome repo",
    description: "A description",
    canonical_url: "https://example.com/awesome",
    topics: ["llm"],
    published_at: "2026-12-13T12:00:00Z",
    sources: ["github"],
    records: [],
    relations: [],
    ...overrides,
  };
}

function ok(overrides: Partial<DocumentDetail> = {}): DocumentDetailResult {
  return { status: "ok", data: makeDoc(overrides) };
}

describe("DocumentDetailView", () => {
  beforeEach(() => {
    router.refresh.mockClear();
  });

  it("renders the title as the only h1", () => {
    render(<DocumentDetailView result={ok()} />);

    const headings = screen.getAllByRole("heading", { level: 1 });
    expect(headings).toHaveLength(1);
    expect(headings[0]).toHaveTextContent("Awesome repo");
  });

  it("shows the description", () => {
    render(<DocumentDetailView result={ok()} />);
    expect(screen.getByText("A description")).toBeInTheDocument();
  });

  it("has a Documents › title breadcrumb", () => {
    render(<DocumentDetailView result={ok()} />);
    const crumbs = screen.getByRole("navigation", { name: /breadcrumb/i });

    expect(
      within(crumbs).getByRole("link", { name: "Documents" }),
    ).toHaveAttribute("href", "/documents");
    expect(within(crumbs).getByText("Awesome repo")).toBeInTheDocument();
  });

  it.each([
    ["repo", "Repository"],
    ["paper", "Paper"],
    ["model", "Model"],
    ["dataset", "Dataset"],
  ] as const)("labels type %s as %s", (type, label) => {
    render(<DocumentDetailView result={ok({ type })} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("links 'Open original' to canonical_url in a new tab", () => {
    render(<DocumentDetailView result={ok()} />);
    const link = screen.getByRole("link", { name: "Open original" });

    expect(link).toHaveAttribute("href", "https://example.com/awesome");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noreferrer");
  });

  it("shows the date in en-US inside a time element with the UTC date", () => {
    const { container } = render(
      <DocumentDetailView
        result={ok({ published_at: "2026-12-13T12:00:00Z" })}
      />,
    );
    const time = container.querySelector("time");

    expect(time?.textContent).toBe("12/13/2026");
    expect(time).toHaveAttribute("datetime", "2026-12-13");
  });

  it("uses the UTC day for an offset timestamp", () => {
    const { container } = render(
      <DocumentDetailView
        result={ok({ published_at: "2026-01-01T23:30:00-05:00" })}
      />,
    );
    const time = container.querySelector("time");

    expect(time?.textContent).toBe("01/02/2026");
    expect(time).toHaveAttribute("datetime", "2026-01-02");
  });

  it("renders no time element when published_at is null", () => {
    const { container } = render(
      <DocumentDetailView result={ok({ published_at: null })} />,
    );
    expect(container.querySelector("time")).toBeNull();
  });

  it("links each topic to /documents?topic=<topic>", () => {
    render(<DocumentDetailView result={ok({ topics: ["llm"] })} />);
    expect(screen.getByRole("link", { name: "llm" })).toHaveAttribute(
      "href",
      "/documents?topic=llm",
    );
  });

  describe("sources", () => {
    it("has an h2 'Sources' and one labelled link per record", () => {
      render(
        <DocumentDetailView
          result={ok({
            records: [
              makeRecord({
                id: 1,
                source: "github",
                source_url: "https://github.com/a/b",
              }),
              makeRecord({
                id: 2,
                source: "hackernews",
                source_url: "https://news.ycombinator.com/item?id=1",
              }),
            ],
          })}
        />,
      );

      expect(
        screen.getByRole("heading", { level: 2, name: "Sources" }),
      ).toBeInTheDocument();
      const gh = screen.getByRole("link", { name: SOURCE_LABELS.github });
      expect(gh).toHaveAttribute("href", "https://github.com/a/b");
      expect(gh).toHaveAttribute("target", "_blank");
      expect(gh).toHaveAttribute("rel", "noreferrer");
      expect(
        screen.getByRole("link", { name: SOURCE_LABELS.hackernews }),
      ).toHaveAttribute("href", "https://news.ycombinator.com/item?id=1");
    });

    it("shows the metrics sorted by key with separators", () => {
      render(
        <DocumentDetailView
          result={ok({
            records: [makeRecord({ metrics: { stars: 1234, forks: 56 } })],
          })}
        />,
      );
      expect(screen.getByText("56 forks · 1,234 stars")).toBeInTheDocument();
    });

    it("uses the singular form when a value is 1", () => {
      render(
        <DocumentDetailView
          result={ok({ records: [makeRecord({ metrics: { stars: 1 } })] })}
        />,
      );
      expect(screen.getByText("1 star")).toBeInTheDocument();
    });

    it("shows hf_hub downloads before likes (sorted by key)", () => {
      render(
        <DocumentDetailView
          result={ok({
            type: "model",
            sources: ["hf_hub"],
            records: [
              makeRecord({
                source: "hf_hub",
                external_id: "model:abc",
                metrics: { likes: 56, downloads: 1234 },
              }),
            ],
          })}
        />,
      );
      expect(
        screen.getByText("1,234 downloads · 56 likes"),
      ).toBeInTheDocument();
    });

    it("shows no metric line when metrics is empty", () => {
      render(
        <DocumentDetailView
          result={ok({ records: [makeRecord({ metrics: {} })] })}
        />,
      );
      const item = screen
        .getByRole("link", { name: SOURCE_LABELS.github })
        .closest("li");

      expect(item).not.toBeNull();
      expect(item?.textContent).toBe(SOURCE_LABELS.github);
    });
  });

  describe("engineering blogs (W2, W3)", () => {
    const blogDoc = () =>
      ok({
        type: "article",
        sources: ["blog"],
        records: [
          makeRecord({
            source: "blog",
            external_id: "https://example.com/post",
            source_url: "https://example.com/post",
            metrics: {},
          }),
        ],
      });

    it("shows the Article badge in the header", () => {
      render(<DocumentDetailView result={blogDoc()} />);
      expect(screen.getByText("Article")).toBeInTheDocument();
    });

    it("shows the Engineering Blogs source link with no metric line", () => {
      render(<DocumentDetailView result={blogDoc()} />);
      const item = screen
        .getByRole("link", { name: "Engineering Blogs" })
        .closest("li");

      expect(item).not.toBeNull();
      expect(item?.textContent).toBe("Engineering Blogs");
    });
  });

  describe("related", () => {
    it("has no 'Related' heading when relations is empty", () => {
      render(<DocumentDetailView result={ok({ relations: [] })} />);
      expect(
        screen.queryByRole("heading", { name: "Related" }),
      ).not.toBeInTheDocument();
    });

    const rel = (
      relation_type: Relation["relation_type"],
      direction: Relation["direction"],
      id: number,
      title: string,
    ) =>
      makeRelation({
        relation_type,
        direction,
        confidence: 1,
        document: { ...makeRelation().document, id, title },
      });

    it.each([
      ["has_code", "outgoing", "Code"],
      ["has_code", "incoming", "Paper"],
      ["cites", "outgoing", "Cites"],
      ["cites", "incoming", "Cited by"],
      ["mentions", "outgoing", "Mentions"],
      ["mentions", "incoming", "Mentioned in"],
    ] as const)("labels %s %s as %s", (type, direction, label) => {
      render(
        <DocumentDetailView
          result={ok({ relations: [rel(type, direction, 7, "Rel doc")] })}
        />,
      );

      expect(
        screen.getByRole("heading", { level: 2, name: "Related" }),
      ).toBeInTheDocument();
      const item = screen.getByRole("link", { name: "Rel doc" }).closest("li")!;
      expect(within(item).getByText(label)).toBeInTheDocument();
    });

    it("links the related title to /documents/<id> and shows its source badges", () => {
      render(
        <DocumentDetailView
          result={ok({
            relations: [
              makeRelation({
                document: {
                  ...makeRelation().document,
                  id: 42,
                  title: "Linked",
                  sources: ["github", "hackernews"],
                },
              }),
            ],
          })}
        />,
      );
      const link = screen.getByRole("link", { name: "Linked" });
      const item = link.closest("li")!;

      expect(link).toHaveAttribute("href", "/documents/42");
      expect(within(item).getByText("GitHub")).toBeInTheDocument();
      expect(within(item).getByText("Hacker News")).toBeInTheDocument();
    });
  });

  it("shows all sources of a paper with a repo and a HN story", () => {
    render(
      <DocumentDetailView
        result={ok({
          type: "paper",
          title: "A paper",
          sources: ["arxiv", "hackernews", "hf_daily_papers"],
          records: [
            makeRecord({
              id: 1,
              source: "hf_daily_papers",
              source_url: "https://huggingface.co/papers/1",
            }),
            makeRecord({
              id: 2,
              source: "arxiv",
              source_url: "https://arxiv.org/abs/1",
            }),
            makeRecord({
              id: 3,
              source: "hackernews",
              source_url: "https://news.ycombinator.com/item?id=3",
            }),
          ],
          relations: [makeRelation()],
        })}
      />,
    );

    for (const label of ["HF Daily Papers", "arXiv", "Hacker News"]) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByText("GitHub")).toBeInTheDocument();
  });

  it("on not_found: h1 'Document not found', explanation and a Back to documents link", () => {
    render(<DocumentDetailView result={{ status: "not_found" }} />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Document not found" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("This document does not exist or was removed."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Back to documents" }),
    ).toHaveAttribute("href", "/documents");
  });

  it("on error: h1 'Document', alert and a Try again button that refreshes", () => {
    render(<DocumentDetailView result={{ status: "error" }} />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Document" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Could not load this document.",
    );

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });
});

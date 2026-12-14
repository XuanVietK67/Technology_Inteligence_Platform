import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DocumentFilters } from "@/components/DocumentFilters";

function getForm(container: HTMLElement): HTMLFormElement {
  const form = container.querySelector("form");
  if (!form) {
    throw new Error("form not found");
  }
  return form;
}

describe("DocumentFilters", () => {
  it("renders a GET form with action /documents", () => {
    const { container } = render(<DocumentFilters query={{}} />);
    const form = getForm(container);

    expect(form.getAttribute("method")?.toLowerCase()).toBe("get");
    expect(form.getAttribute("action")).toBe("/documents");
  });

  it("renders the Search input named q", () => {
    render(<DocumentFilters query={{}} />);
    expect(screen.getByLabelText("Search")).toHaveAttribute("name", "q");
  });

  it("renders the Source select named source", () => {
    render(<DocumentFilters query={{}} />);
    const select = screen.getByLabelText("Source");
    expect(select.tagName).toBe("SELECT");
    expect(select).toHaveAttribute("name", "source");
  });

  it("renders the Topic input named topic", () => {
    render(<DocumentFilters query={{}} />);
    expect(screen.getByLabelText("Topic")).toHaveAttribute("name", "topic");
  });

  it("renders the date inputs with names and type date", () => {
    render(<DocumentFilters query={{}} />);
    const from = screen.getByLabelText("Published from");
    const to = screen.getByLabelText("Published to");

    expect(from).toHaveAttribute("name", "published_from");
    expect(from).toHaveAttribute("type", "date");
    expect(to).toHaveAttribute("name", "published_to");
    expect(to).toHaveAttribute("type", "date");
  });

  it("lists the seven source options (Engineering Blogs last) in order with their values", () => {
    render(<DocumentFilters query={{}} />);
    const options = within(screen.getByLabelText("Source")).getAllByRole(
      "option",
    );

    expect(
      options.map((o) => [o.textContent, o.getAttribute("value")]),
    ).toEqual([
      ["All sources", ""],
      ["GitHub", "github"],
      ["Hacker News", "hackernews"],
      ["HF Daily Papers", "hf_daily_papers"],
      ["arXiv", "arxiv"],
      ["HF Hub", "hf_hub"],
      ["Engineering Blogs", "blog"],
    ]);
  });

  it("selects Engineering Blogs when query.source is blog", () => {
    render(<DocumentFilters query={{ source: "blog" }} />);
    expect(screen.getByLabelText("Source")).toHaveValue("blog");
  });

  it("renders a Search submit button as the only button", () => {
    render(<DocumentFilters query={{}} />);
    const button = screen.getByRole("button", { name: "Search" });

    expect(button).toHaveAttribute("type", "submit");
    expect(screen.getAllByRole("button")).toHaveLength(1);
  });

  it("renders a Clear filters link to /documents", () => {
    render(<DocumentFilters query={{}} />);
    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
      "href",
      "/documents",
    );
  });

  it("takes field defaults from query", () => {
    render(
      <DocumentFilters
        query={{
          q: "rust",
          source: "arxiv",
          topic: "llm",
          published_from: "2026-01-01",
          published_to: "2026-02-01",
        }}
      />,
    );

    expect(screen.getByLabelText("Search")).toHaveValue("rust");
    expect(screen.getByLabelText("Source")).toHaveValue("arxiv");
    expect(screen.getByLabelText("Topic")).toHaveValue("llm");
    expect(screen.getByLabelText("Published from")).toHaveValue("2026-01-01");
    expect(screen.getByLabelText("Published to")).toHaveValue("2026-02-01");
  });

  it("has empty defaults and All sources when query is empty", () => {
    render(<DocumentFilters query={{}} />);

    expect(screen.getByLabelText("Search")).toHaveValue("");
    expect(screen.getByLabelText("Source")).toHaveValue("");
    expect(screen.getByLabelText("Topic")).toHaveValue("");
    expect(screen.getByLabelText("Published from")).toHaveValue("");
    expect(screen.getByLabelText("Published to")).toHaveValue("");
  });

  it("has no hidden page input", () => {
    const { container } = render(<DocumentFilters query={{ page: 3 }} />);
    const form = getForm(container);

    expect(form.querySelector('input[name="page"]')).toBeNull();
    expect(form.querySelector('input[type="hidden"]')).toBeNull();
  });
});

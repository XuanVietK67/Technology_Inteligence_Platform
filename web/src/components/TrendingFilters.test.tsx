import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TrendingFilters } from "@/components/TrendingFilters";

describe("TrendingFilters", () => {
  it("renders a GET form with action /trending", () => {
    const { container } = render(<TrendingFilters query={{}} />);
    const form = container.querySelector("form");

    expect(form?.getAttribute("method")?.toLowerCase()).toBe("get");
    expect(form?.getAttribute("action")).toBe("/trending");
  });

  it("renders the Window select with its id and name", () => {
    render(<TrendingFilters query={{}} />);
    const select = screen.getByLabelText("Window");

    expect(select.tagName).toBe("SELECT");
    expect(select).toHaveAttribute("id", "trending-window");
    expect(select).toHaveAttribute("name", "window");
  });

  it("renders the Source select with its id and name", () => {
    render(<TrendingFilters query={{}} />);
    const select = screen.getByLabelText("Source");

    expect(select.tagName).toBe("SELECT");
    expect(select).toHaveAttribute("id", "trending-source");
    expect(select).toHaveAttribute("name", "source");
  });

  it("renders the Topic input with its id and name", () => {
    render(<TrendingFilters query={{}} />);
    const input = screen.getByLabelText("Topic");

    expect(input).toHaveAttribute("id", "trending-topic");
    expect(input).toHaveAttribute("name", "topic");
  });

  it("lists the window options in order with their values", () => {
    render(<TrendingFilters query={{}} />);
    const options = within(screen.getByLabelText("Window")).getAllByRole(
      "option",
    );

    expect(
      options.map((o) => [o.textContent, o.getAttribute("value")]),
    ).toEqual([
      ["Last 24 hours", "24h"],
      ["Last 7 days", "7d"],
    ]);
  });

  it("lists the source options in order with their values, HF Hub last, without arXiv", () => {
    render(<TrendingFilters query={{}} />);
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
      ["HF Hub", "hf_hub"],
    ]);
  });

  it("has no Engineering Blogs option", () => {
    render(<TrendingFilters query={{}} />);
    const select = screen.getByLabelText("Source");

    expect(
      within(select).queryByRole("option", { name: "Engineering Blogs" }),
    ).not.toBeInTheDocument();
    expect(select.querySelector('option[value="blog"]')).toBeNull();
  });

  it("renders an Apply submit button as the only button", () => {
    render(<TrendingFilters query={{}} />);
    const button = screen.getByRole("button", { name: "Apply" });

    expect(button).toHaveAttribute("type", "submit");
    expect(screen.getAllByRole("button")).toHaveLength(1);
  });

  it("renders a Clear filters link to /trending", () => {
    render(<TrendingFilters query={{}} />);

    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
      "href",
      "/trending",
    );
  });

  it("takes field defaults from query", () => {
    render(
      <TrendingFilters
        query={{ window: "7d", source: "hackernews", topic: "llm" }}
      />,
    );

    expect(screen.getByLabelText("Window")).toHaveValue("7d");
    expect(screen.getByLabelText("Source")).toHaveValue("hackernews");
    expect(screen.getByLabelText("Topic")).toHaveValue("llm");
  });

  it("defaults to 24h, All sources and an empty topic", () => {
    render(<TrendingFilters query={{}} />);

    expect(screen.getByLabelText("Window")).toHaveValue("24h");
    expect(screen.getByLabelText("Source")).toHaveValue("");
    expect(screen.getByLabelText("Topic")).toHaveValue("");
  });

  it("has no hidden page input", () => {
    const { container } = render(<TrendingFilters query={{ page: 3 }} />);
    const form = container.querySelector("form");

    expect(form?.querySelector('input[name="page"]')).toBeNull();
    expect(form?.querySelector('input[type="hidden"]')).toBeNull();
  });
});

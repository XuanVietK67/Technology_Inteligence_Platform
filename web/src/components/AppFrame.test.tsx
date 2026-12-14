import { render, screen, within } from "@testing-library/react";
import type { ComponentProps } from "react";
import { describe, expect, it, vi } from "vitest";
import { AppFrame } from "./AppFrame";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));

function renderFrame(props: Partial<ComponentProps<typeof AppFrame>> = {}) {
  return render(
    <AppFrame active="documents" title="Documents" {...props}>
      <p>Frame body</p>
    </AppFrame>,
  );
}

describe("AppFrame", () => {
  it("renders exactly one h1 with the title", () => {
    renderFrame({ title: "Trending", active: "trending" });

    const headings = screen.getAllByRole("heading", { level: 1 });
    expect(headings).toHaveLength(1);
    expect(headings[0]).toHaveTextContent("Trending");
  });

  it("renders the children", () => {
    renderFrame();
    expect(screen.getByText("Frame body")).toBeInTheDocument();
  });

  it("shows the brand name Techintel", () => {
    renderFrame();
    expect(screen.getAllByText("Techintel").length).toBeGreaterThan(0);
  });

  it.each([
    ["Home", "/"],
    ["Documents", "/documents"],
    ["Trending", "/trending"],
  ])("has a %s nav link to %s", (name, href) => {
    renderFrame();
    const links = screen
      .getAllByRole("link", { name })
      .filter((l) => l.getAttribute("href") === href);

    expect(links.length).toBeGreaterThan(0);
  });

  it("marks the active nav item with aria-current", () => {
    renderFrame({ active: "trending", title: "Trending" });
    const current = screen
      .getAllByRole("link", { name: "Trending" })
      .filter((l) => l.getAttribute("aria-current"));

    expect(current.length).toBeGreaterThan(0);
    expect(
      screen
        .getAllByRole("link", { name: "Home" })
        .some((l) => l.getAttribute("aria-current")),
    ).toBe(false);
  });

  it("uses the title as the default breadcrumb", () => {
    renderFrame({ title: "Trending", active: "trending" });
    const crumbs = screen.getByRole("navigation", { name: /breadcrumb/i });

    expect(within(crumbs).getByText("Trending")).toBeInTheDocument();
  });

  it("renders the given breadcrumbs, with a link when href is set", () => {
    renderFrame({
      title: "Some document",
      breadcrumbs: [
        { label: "Documents", href: "/documents" },
        { label: "Some document" },
      ],
    });
    const crumbs = screen.getByRole("navigation", { name: /breadcrumb/i });

    expect(
      within(crumbs).getByRole("link", { name: "Documents" }),
    ).toHaveAttribute("href", "/documents");
    expect(within(crumbs).getByText("Some document")).toBeInTheDocument();
  });

  it("renders the subtitle and the actions", () => {
    renderFrame({
      subtitle: <span>Sub text</span>,
      actions: <a href="https://example.com/x">Act now</a>,
    });

    expect(screen.getByText("Sub text")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Act now" })).toHaveAttribute(
      "href",
      "https://example.com/x",
    );
  });

  it("has no account menu", () => {
    renderFrame();
    expect(
      screen.queryByRole("button", { name: /account|guest|user/i }),
    ).not.toBeInTheDocument();
  });
});

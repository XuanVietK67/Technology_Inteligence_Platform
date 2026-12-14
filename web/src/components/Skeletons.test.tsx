import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DetailSkeleton, TableSkeleton } from "./Skeletons";

describe("TableSkeleton", () => {
  it("is busy and labelled with the given label", () => {
    render(<TableSkeleton label="Loading documents" />);

    expect(screen.getByLabelText("Loading documents")).toHaveAttribute(
      "aria-busy",
      "true",
    );
  });

  it("uses the label for trending too", () => {
    render(<TableSkeleton label="Loading trending documents" />);

    expect(
      screen.getByLabelText("Loading trending documents"),
    ).toHaveAttribute("aria-busy", "true");
  });

  it("shows no real content (no links, no headings)", () => {
    render(<TableSkeleton label="Loading documents" />);

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading")).not.toBeInTheDocument();
  });
});

describe("DetailSkeleton", () => {
  it("is busy and labelled Loading document", () => {
    render(<DetailSkeleton />);

    expect(screen.getByLabelText("Loading document")).toHaveAttribute(
      "aria-busy",
      "true",
    );
  });

  it("shows no real content (no links, no headings)", () => {
    render(<DetailSkeleton />);

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading")).not.toBeInTheDocument();
  });
});

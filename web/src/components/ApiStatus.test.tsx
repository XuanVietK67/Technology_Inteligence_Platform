import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ApiStatus } from "./ApiStatus";

describe("ApiStatus", () => {
  it("renders the badge API: ok when status is ok", () => {
    render(<ApiStatus status="ok" />);
    expect(screen.getByText("API: ok")).toBeInTheDocument();
  });

  it("renders the badge API: down when status is down", () => {
    render(<ApiStatus status="down" />);
    expect(screen.getByText("API: down")).toBeInTheDocument();
  });

  it("shows only one of the two states", () => {
    render(<ApiStatus status="ok" />);
    expect(screen.queryByText("API: down")).not.toBeInTheDocument();
  });
});

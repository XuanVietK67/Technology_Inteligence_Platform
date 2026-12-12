import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ApiStatus } from "./ApiStatus";

describe("ApiStatus", () => {
  it("renders API: ok when status is ok", () => {
    render(<ApiStatus status="ok" />);
    expect(screen.getByRole("status")).toHaveTextContent("API: ok");
  });

  it("renders API: down when status is down", () => {
    render(<ApiStatus status="down" />);
    expect(screen.getByRole("status")).toHaveTextContent("API: down");
  });
});

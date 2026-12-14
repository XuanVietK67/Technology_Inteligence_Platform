import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RetryButton } from "./RetryButton";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));

describe("RetryButton", () => {
  beforeEach(() => {
    router.push.mockClear();
    router.refresh.mockClear();
  });

  it("renders a button labelled Try again", () => {
    render(<RetryButton />);
    expect(
      screen.getByRole("button", { name: "Try again" }),
    ).toBeInTheDocument();
  });

  it("calls router.refresh() once when clicked", () => {
    render(<RetryButton />);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("does not refresh before it is clicked", () => {
    render(<RetryButton />);
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

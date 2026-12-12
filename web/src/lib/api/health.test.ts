import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchApiHealth } from "./health";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("fetchApiHealth", () => {
  it("returns ok on 200 with status ok", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(fetchApiHealth("http://localhost:8000/")).resolves.toBe("ok");
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/health",
      expect.objectContaining({
        cache: "no-store",
      }),
    );
  });

  it("returns down on 503 response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: "error" }), {
          status: 503,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    await expect(fetchApiHealth("http://localhost:8000")).resolves.toBe("down");
  });

  it("returns down on network error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("fetch failed")),
    );

    await expect(fetchApiHealth("http://localhost:8000")).resolves.toBe("down");
  });

  it("returns down on timeout", async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      expect(input).toBe("http://localhost:8000/health");
      return new Promise<Response>((_, reject) => {
        const signal = init?.signal;
        if (!signal) {
          return;
        }
        if (signal.aborted) {
          reject(signal.reason);
          return;
        }
        signal.addEventListener("abort", () => reject(signal.reason), {
          once: true,
        });
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(fetchApiHealth("http://localhost:8000", 10)).resolves.toBe(
      "down",
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[1]?.signal?.aborted).toBe(true);
  });
});

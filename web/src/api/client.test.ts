import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, setToken } from "./client";

afterEach(() => {
  vi.restoreAllMocks();
  setToken(null);
});

describe("api", () => {
  it("prefixes /api and sends the token", async () => {
    setToken("abc");
    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    await expect(api("/healthz")).resolves.toEqual({ ok: true });
    const [url, init] = spy.mock.calls[0]!;
    expect(url).toBe("/api/healthz");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer abc");
  });

  it("turns the server's detail into the error message", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Book not found." }), { status: 404 }),
    );
    await expect(api("/books/9")).rejects.toEqual(new ApiError(404, "Book not found."));
  });
});

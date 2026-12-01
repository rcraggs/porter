import { afterEach, describe, expect, it, vi } from "vitest";
import { request, withQuery } from "./api";

afterEach(() => vi.restoreAllMocks());

describe("request", () => {
  it("serialises JSON bodies and returns JSON", async () => {
    global.fetch = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ id: 7 }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    ));

    await expect(request("/samples/7", {
      method: "PATCH",
      body: { title: "Chorus" },
    })).resolves.toEqual({ id: 7 });

    expect(fetch).toHaveBeenCalledWith("/samples/7", expect.objectContaining({
      method: "PATCH",
      body: JSON.stringify({ title: "Chorus" }),
      headers: expect.objectContaining({ "Content-Type": "application/json" }),
    }));
  });

  it("exposes server validation messages", async () => {
    global.fetch = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ detail: "Song not found" }),
      { status: 404, headers: { "Content-Type": "application/json" } },
    ));

    await expect(request("/songs/999")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Song not found",
    });
  });

  it("distinguishes an unavailable server from an HTTP error", async () => {
    global.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(request("/samples")).rejects.toEqual(
      expect.objectContaining({
        name: "ApiError",
        status: 0,
        message: "The application server is unavailable.",
      }),
    );
  });

  it("preserves AbortError", async () => {
    const error = new DOMException("Aborted", "AbortError");
    global.fetch = vi.fn().mockRejectedValue(error);
    await expect(request("/samples")).rejects.toBe(error);
  });
});

describe("withQuery", () => {
  it("omits empty values and encodes supplied values", () => {
    expect(withQuery("/songs/3/candidates", { purpose: "Middle 8", unused: null }))
      .toBe("/songs/3/candidates?purpose=Middle+8");
  });
});

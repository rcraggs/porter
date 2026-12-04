import { afterEach, describe, expect, it, vi } from "vitest";
import { checkServerHealth, request, withQuery } from "./api";

afterEach(() => vi.restoreAllMocks());

describe("request", () => {
  it("serialises JSON bodies and returns JSON", async () => {
    global.fetch = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ id: 7 }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    ));

    await expect(request("/api/samples/7", {
      method: "PATCH",
      body: { title: "Chorus" },
    })).resolves.toEqual({ id: 7 });

    expect(fetch).toHaveBeenCalledWith("/api/samples/7", expect.objectContaining({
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

    await expect(request("/api/songs/999")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Song not found",
    });
  });

  it("distinguishes an unavailable server from an HTTP error", async () => {
    global.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(request("/api/samples")).rejects.toEqual(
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
    await expect(request("/api/samples")).rejects.toBe(error);
  });
});

describe("withQuery", () => {
  it("omits empty values and encodes supplied values", () => {
    expect(withQuery("/api/songs/3/candidates", { purpose: "Middle 8", unused: null }))
      .toBe("/api/songs/3/candidates?purpose=Middle+8");
  });
});

describe("checkServerHealth", () => {
  it("returns normalisation configuration from the existing health request", async () => {
    global.fetch = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({
        status: "ok",
        normalisation: {
          target_lufs: -22,
          max_gain_db: 18,
          max_true_peak_dbtp: -2,
        },
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    ));

    await expect(checkServerHealth()).resolves.toMatchObject({
      normalisation: {
        target_lufs: -22,
        max_gain_db: 18,
        max_true_peak_dbtp: -2,
      },
    });
  });
});

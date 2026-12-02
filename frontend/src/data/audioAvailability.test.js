import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  AUDIO_CACHE_NAME,
  isSampleAudioCached,
  readCachedAudioSampleIds,
} from "./audioSync";

class MemoryCache {
  constructor() { this.items = new Map(); }
  key(request) {
    if (request instanceof Request) return request.url;
    return new URL(request, window.location.origin).href;
  }
  async match(request) { return this.items.get(this.key(request)); }
  async put(request, response) { this.items.set(this.key(request), response); }
  async keys() { return [...this.items.keys()].map((url) => new Request(url)); }
}

let cache;

beforeEach(() => {
  cache = new MemoryCache();
  vi.stubGlobal("caches", {
    open: vi.fn().mockResolvedValue(cache),
    delete: vi.fn().mockResolvedValue(true),
  });
});

afterEach(() => vi.unstubAllGlobals());

describe("offline audio availability", () => {
  it("returns sample IDs from versioned managed audio cache keys", async () => {
    await cache.put("/api/samples/12/audio?v=hash-12", new Response("audio"));
    await cache.put("/api/samples/34/audio?v=hash-34", new Response("audio"));
    await cache.put("/unrelated", new Response("other"));

    const ids = await readCachedAudioSampleIds();

    expect(caches.open).toHaveBeenCalledWith(AUDIO_CACHE_NAME);
    expect([...ids].sort((a, b) => a - b)).toEqual([12, 34]);
  });

  it("requires the exact audio version for a cache hit", async () => {
    const versionA = { id: 12, audio_version: "hash-a" };
    const versionB = { id: 12, audio_version: "hash-b" };

    await expect(isSampleAudioCached(versionA)).resolves.toBe(false);

    await cache.put(
      "/api/samples/12/audio?v=hash-a",
      new Response("audio-a"),
    );

    await expect(isSampleAudioCached(versionA)).resolves.toBe(true);
    await expect(isSampleAudioCached(versionB)).resolves.toBe(false);
  });
});

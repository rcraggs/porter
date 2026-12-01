import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  AUDIO_CACHE_NAME,
  isSampleAudioCached,
  readCachedAudioSampleIds,
} from "./audioSync";

class MemoryCache {
  constructor() { this.items = new Map(); }
  key(request) {
    if (request instanceof Request) {
      return request.url;
    }

    return new URL(request, window.location.origin).href;
  }
  async match(request) { return this.items.get(this.key(request)); }
  async put(request, response) { this.items.set(this.key(request), response); }
  async keys() { return [...this.items.keys()].map((url) => new Request(url)); }
}

let cache;

beforeEach(() => {
  cache = new MemoryCache();
  vi.stubGlobal("caches", { open: vi.fn().mockResolvedValue(cache) });
});

afterEach(() => vi.unstubAllGlobals());

describe("offline audio availability", () => {
  it("returns the sample IDs stored in the managed audio cache", async () => {
    await cache.put("/samples/12/audio", new Response("audio"));
    await cache.put("/samples/34/audio", new Response("audio"));
    await cache.put("/unrelated", new Response("other"));

    const ids = await readCachedAudioSampleIds();

    expect(caches.open).toHaveBeenCalledWith(AUDIO_CACHE_NAME);
    expect([...ids].sort((a, b) => a - b)).toEqual([12, 34]);
  });

  it("checks one sample against Cache Storage", async () => {
    const sample = { id: 12, audio_url: "/samples/12/audio" };
    await expect(isSampleAudioCached(sample)).resolves.toBe(false);
    await cache.put(sample.audio_url, new Response("audio"));
    await expect(isSampleAudioCached(sample)).resolves.toBe(true);
  });
});

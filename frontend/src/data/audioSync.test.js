import "fake-indexeddb/auto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  AUDIO_CACHE_NAME,
  eligibleAudioSamples,
  shouldCacheSampleAudio,
  syncOfflineAudio,
} from "./audioSync";
import { offlineDb } from "./db";

function taggedSample({ id, audioVersion = `hash-${id}`, sampleStatus, songStatus, song = true, triagedAt = null }) {
  return {
    id,
    filename: `${id}.mp3`,
    audio_version: audioVersion,
    audio_url: `/api/samples/${id}/audio?v=${audioVersion}`,
    triaged_at: triagedAt,
    tags: sampleStatus
      ? [{ id: id * 10, category: "Sample Status", name: sampleStatus }]
      : [],
    song: song
      ? {
          id: id * 100,
          title: `Song ${id}`,
          tags: songStatus
            ? [{ id: id * 1000, category: "Song Status", name: songStatus }]
            : [],
        }
      : null,
  };
}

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
  async delete(request) { return this.items.delete(this.key(request)); }
  async keys() { return [...this.items.keys()].map((url) => new Request(url)); }
}

let memoryCache;

beforeEach(async () => {
  await offlineDb.delete();
  await offlineDb.open();
  memoryCache = new MemoryCache();
  vi.stubGlobal("caches", {
    open: vi.fn().mockResolvedValue(memoryCache),
    delete: vi.fn().mockResolvedValue(true),
  });
});

afterEach(async () => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  await offlineDb.delete();
});

describe("audio eligibility", () => {
  it.each([
    [taggedSample({ id: 1, songStatus: "Current" }), true],
    [taggedSample({ id: 2 }), true],
    [taggedSample({ id: 3, song: false }), true],
    [taggedSample({ id: 4, song: false, triagedAt: "2026-01-01" }), true],
    [taggedSample({ id: 5, songStatus: "Finished" }), false],
    [taggedSample({ id: 6, songStatus: "Recorded" }), false],
    [taggedSample({ id: 7, songStatus: "Abandoned" }), false],
    [taggedSample({ id: 8, songStatus: "Current", sampleStatus: "Redundant" }), false],
  ])("applies the offline policy to sample %s", (sample, expected) => {
    expect(shouldCacheSampleAudio(sample)).toBe(expected);
  });

  it("returns only eligible samples", () => {
    const all = [
      taggedSample({ id: 1, songStatus: "Current" }),
      taggedSample({ id: 2, songStatus: "Recorded" }),
      taggedSample({ id: 3, song: false }),
    ];
    expect(eligibleAudioSamples(all).map((sample) => sample.id)).toEqual([1, 3]);
  });
});

describe("audio synchronisation", () => {
  it("downloads missing eligible audio and removes obsolete cached audio", async () => {
    await memoryCache.put(
      new Request("http://localhost/samples/99/audio?v=old"),
      new Response("obsolete", { headers: { "content-length": "8" } }),
    );
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async (request) =>
      new Response(`audio-${request.url}`, {
        status: 200,
        headers: { "content-type": "audio/mpeg" },
      }),
    ));
    const samples = [
      taggedSample({ id: 1, songStatus: "Current" }),
      taggedSample({ id: 2, songStatus: "Finished" }),
      taggedSample({ id: 3, song: false }),
    ];

    const result = await syncOfflineAudio({ samples });

    expect(caches.open).toHaveBeenCalledWith(AUDIO_CACHE_NAME);
    expect(result.state).toBe("ready");
    expect(result.requiredCount).toBe(2);
    expect(result.cachedCount).toBe(2);
    expect(result.failedCount).toBe(0);
    expect(await memoryCache.match("http://localhost/samples/99/audio?v=old")).toBeUndefined();
  });

  it("replaces an old audio version when the same sample ID points to new content", async () => {
    await memoryCache.put(
      "/api/samples/60/audio?v=old-hash",
      new Response("old-audio"),
    );
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async (request) =>
      new Response(`new-audio-${request.url}`, {
        status: 200,
        headers: { "content-type": "audio/mpeg" },
      }),
    ));

    const result = await syncOfflineAudio({
      samples: [taggedSample({ id: 60, audioVersion: "new-hash", song: false })],
    });

    expect(result.state).toBe("ready");
    expect(await memoryCache.match("/api/samples/60/audio?v=old-hash")).toBeUndefined();
    expect(await memoryCache.match("/api/samples/60/audio?v=new-hash")).toBeDefined();
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it("does not re-download the same sample ID with the same audio version", async () => {
    await memoryCache.put(
      "/api/samples/60/audio?v=same-hash",
      new Response("current-audio"),
    );
    vi.stubGlobal("fetch", vi.fn());

    const result = await syncOfflineAudio({
      samples: [taggedSample({ id: 60, audioVersion: "same-hash", song: false })],
    });

    expect(result.state).toBe("ready");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("deletes obsolete v1 and v2 caches", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async (request) =>
      new Response(`audio-${request.url}`, { status: 200 }),
    ));

    await syncOfflineAudio({ samples: [] });

    expect(caches.delete).toHaveBeenCalledWith("song-ideas-audio-v1");
    expect(caches.delete).toHaveBeenCalledWith("song-ideas-audio-v2");
  });

  it("reports incomplete when a download fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 500 })));
    const result = await syncOfflineAudio({
      samples: [taggedSample({ id: 1, songStatus: "Current" })],
    });
    expect(result.state).toBe("incomplete");
    expect(result.failedCount).toBe(1);
    expect(result.cachedCount).toBe(0);
  });
});

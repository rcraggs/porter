import "fake-indexeddb/auto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./api";
import { offlineDb, readLibrarySnapshot, replaceLibrarySnapshot } from "./db";
import { libraryRepository } from "./libraryRepository";
import { samplesRepository } from "./samplesRepository";
import { songsRepository } from "./songsRepository";
import { tagsRepository } from "./tagsRepository";

const samples = [
  {
    id: 10,
    filename: "verse.mp3",
    title: "Verse",
    song: { id: 1, title: "Apples" },
    bpm_source: "manual",
    loudness_lufs: -21.4,
  },
  { id: 11, filename: "chorus.mp3", title: "Chorus", song: { id: 1, title: "Apples" } },
  { id: 12, filename: "loose.mp3", title: "Loose", song: null },
];
const songs = [
  { id: 1, title: "Apples" },
  { id: 2, title: "Bananas" },
];
const tagCategories = [
  { id: 1, name: "Purpose", sort_order: 0, tags: [{ id: 1, name: "Verse" }] },
];

function unavailable(status = 502) {
  return new ApiError(`Request failed (${status})`, { status });
}

beforeEach(async () => {
  vi.restoreAllMocks();
  await offlineDb.delete();
  await offlineDb.open();
});

afterEach(async () => {
  vi.restoreAllMocks();
  await offlineDb.delete();
});

describe("libraryRepository", () => {
  it("caches a successful online library load and records lastSuccessfulSync", async () => {
    vi.spyOn(samplesRepository, "list").mockResolvedValue(samples);
    vi.spyOn(songsRepository, "list").mockResolvedValue(songs);
    vi.spyOn(tagsRepository, "listActive").mockResolvedValue(tagCategories);

    const result = await libraryRepository.load();
    const cached = await readLibrarySnapshot();

    expect(result.source).toBe("server");
    expect(result.samples).toEqual(samples);
    expect(cached.samples).toEqual(expect.arrayContaining(samples));
    expect(cached.songs).toEqual(expect.arrayContaining(songs));
    expect(cached.tagCategories).toEqual(expect.arrayContaining(tagCategories));
    expect(cached.lastSuccessfulSync).toBeTruthy();
    expect(Number.isNaN(Date.parse(cached.lastSuccessfulSync))).toBe(false);
  });

  it.each([0, 502, 503, 504])(
    "falls back to IndexedDB when server availability fails with status %s",
    async (status) => {
      await replaceLibrarySnapshot({ samples, songs, tagCategories });
      vi.spyOn(samplesRepository, "list").mockRejectedValue(unavailable(status));
      vi.spyOn(songsRepository, "list").mockRejectedValue(unavailable(status));
      vi.spyOn(tagsRepository, "listActive").mockRejectedValue(unavailable(status));

      const result = await libraryRepository.load();

      expect(result.source).toBe("cache");
      expect(result.samples).toEqual(expect.arrayContaining(samples));
      expect(result.songs).toEqual(expect.arrayContaining(songs));
      expect(result.tagCategories).toEqual(expect.arrayContaining(tagCategories));
    },
  );

  it("reports a clear error when the server is unavailable and no cache exists", async () => {
    vi.spyOn(samplesRepository, "list").mockRejectedValue(unavailable(502));
    vi.spyOn(songsRepository, "list").mockRejectedValue(unavailable(502));
    vi.spyOn(tagsRepository, "listActive").mockRejectedValue(unavailable(502));

    await expect(libraryRepository.load()).rejects.toMatchObject({
      status: 0,
      message: "The application server is unavailable and no offline library has been saved yet.",
    });
  });

  it("does not disguise an application error such as HTTP 500 as offline mode", async () => {
    vi.spyOn(samplesRepository, "list").mockRejectedValue(new ApiError("Server error", { status: 500 }));
    vi.spyOn(songsRepository, "list").mockResolvedValue(songs);
    vi.spyOn(tagsRepository, "listActive").mockResolvedValue(tagCategories);

    await expect(libraryRepository.load()).rejects.toMatchObject({
      status: 500,
      message: "Server error",
    });
  });

  it("returns a cached song with only that song's cached samples and no candidates", async () => {
    await replaceLibrarySnapshot({ samples, songs, tagCategories });
    vi.spyOn(songsRepository, "get").mockRejectedValue(unavailable(502));
    vi.spyOn(
      songsRepository,
      "possibleMatches",
    ).mockRejectedValue(unavailable(502));
    vi.spyOn(songsRepository, "list").mockRejectedValue(unavailable(502));
    vi.spyOn(tagsRepository, "listActive").mockRejectedValue(unavailable(502));

    const result = await libraryRepository.loadSong(1);

    expect(result.source).toBe("cache");
    expect(result.song).toEqual({ id: 1, title: "Apples" });
    expect(result.samples.map((sample) => sample.id).sort()).toEqual([10, 11]);
    expect(result.candidateSamples).toEqual([]);
    expect(result.tagCategories).toEqual(expect.arrayContaining(tagCategories));
  });

  it("returns 404 when a requested song is not present in the offline cache", async () => {
    await replaceLibrarySnapshot({ samples, songs, tagCategories });
    vi.spyOn(songsRepository, "get").mockRejectedValue(unavailable(502));
    vi.spyOn(
      songsRepository,
      "possibleMatches",
    ).mockRejectedValue(unavailable(502));
    vi.spyOn(songsRepository, "list").mockRejectedValue(unavailable(502));
    vi.spyOn(tagsRepository, "listActive").mockRejectedValue(unavailable(502));

    await expect(libraryRepository.loadSong(999)).rejects.toMatchObject({
      status: 404,
      message: "This song is not available in the offline library.",
    });
  });

  it("preserves bpm_source without rejecting older cached samples", async () => {
    const olderSample = {
      id: 13,
      filename: "legacy.mp3",
      title: "Legacy",
      song: null,
    };
    await replaceLibrarySnapshot({
      samples: [samples[0], olderSample],
      songs,
      tagCategories,
    });

    const cached = await readLibrarySnapshot();

    expect(cached.samples.find((sample) => sample.id === 10).bpm_source)
      .toBe("manual");
    expect(cached.samples.find((sample) => sample.id === 10).loudness_lufs)
      .toBe(-21.4);
    expect(cached.samples.find((sample) => sample.id === 13).bpm_source)
      .toBeUndefined();
    expect(cached.samples.find((sample) => sample.id === 13).loudness_lufs)
      .toBeUndefined();
  });
});

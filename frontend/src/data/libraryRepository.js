import { ApiError } from "./api";
import {
  mergeSongSnapshot,
  readLibrarySnapshot,
  readSongSnapshot,
  replaceLibrarySnapshot,
  replaceSamplesAndSongs,
} from "./db";
import { samplesRepository } from "./samplesRepository";
import { songsRepository } from "./songsRepository";
import { tagsRepository } from "./tagsRepository";

function isServerUnavailable(error) {
  // A direct browser request produces status 0 when the server cannot be reached.
  // During Vite development, the dev proxy converts the same condition to 502.
  // 503/504 are equivalent upstream-unavailable responses in production proxies.
  return (
    error instanceof ApiError &&
    [0, 502, 503, 504].includes(error.status)
  );
}


function announceLibrarySynced(samples) {
  window.dispatchEvent(
    new CustomEvent("song-ideas:library-synced", { detail: { samples } }),
  );
}

function noCacheError() {
  return new ApiError(
    "The application server is unavailable and no offline library has been saved yet.",
    { status: 0 },
  );
}

export const libraryRepository = {
  async load({ signal } = {}) {
    try {
      const [samples, tagCategories, songs] = await Promise.all([
        samplesRepository.list({ signal }),
        tagsRepository.listActive({ signal }),
        songsRepository.list({ signal }),
      ]);

      console.log("Library API responses", {
        samples,
        tagCategories,
        songs,
      });

      console.log("Library API response types", {
        samplesConstructor: samples?.constructor?.name,
        tagCategoriesConstructor: tagCategories?.constructor?.name,
        songsConstructor: songs?.constructor?.name,

        samplesIsArray: Array.isArray(samples),
        tagCategoriesIsArray: Array.isArray(tagCategories),
        songsIsArray: Array.isArray(songs),
      });
      const lastSuccessfulSync = await replaceLibrarySnapshot({
        samples,
        songs,
        tagCategories,
      });
      announceLibrarySynced(samples);
      return {
        samples,
        tagCategories,
        songs,
        source: "server",
        lastSuccessfulSync,
      };
    } catch (error) {
      if (error?.name === "AbortError" || !isServerUnavailable(error)) throw error;
      const cached = await readLibrarySnapshot();
      if (!cached.samples.length && !cached.songs.length && !cached.tagCategories.length) {
        throw noCacheError();
      }
      return { ...cached, source: "cache" };
    }
  },

  async refreshSamplesAndSongs({ signal } = {}) {
    try {
      const [samples, songs] = await Promise.all([
        samplesRepository.list({ signal }),
        songsRepository.list({ signal }),
      ]);
      const lastSuccessfulSync = await replaceSamplesAndSongs({ samples, songs });
      announceLibrarySynced(samples);
      return { samples, songs, source: "server", lastSuccessfulSync };
    } catch (error) {
      if (error?.name === "AbortError" || !isServerUnavailable(error)) throw error;
      const cached = await readLibrarySnapshot();
      if (!cached.samples.length && !cached.songs.length) throw noCacheError();
      return {
        samples: cached.samples,
        songs: cached.songs,
        source: "cache",
        lastSuccessfulSync: cached.lastSuccessfulSync,
      };
    }
  },

  async loadSong(songId, { purpose = null, signal } = {}) {
    try {
      const [detail, possibleMatches, tagCategories, songs] = await Promise.all([
        songsRepository.get(songId, { signal }),
        songsRepository.possibleMatches(songId, { signal }),
        tagsRepository.listActive({ signal }),
        songsRepository.list({ signal }),
      ]);
      const lastSuccessfulSync = await mergeSongSnapshot({
        song: detail.song,
        samples: detail.samples,
        songs,
        tagCategories,
      });
      return {
        song: detail.song,
        samples: detail.samples,
        possibleMatchSamples: possibleMatches.samples,
        candidateSamples: [],
        tagCategories,
        songs,
        source: "server",
        lastSuccessfulSync,
      };
    } catch (error) {
      if (error?.name === "AbortError" || !isServerUnavailable(error)) throw error;
      const cached = await readSongSnapshot(songId);
      if (!cached.song) {
        throw new ApiError("This song is not available in the offline library.", {
          status: 404,
        });
      }
      return {
        ...cached,
        possibleMatchSamples: [],
        candidateSamples: [],
        source: "cache",
      };
    }
  },
};

import { readLibrarySnapshot, getMetadata, setMetadata } from "./db";
import { samplesRepository } from "./samplesRepository";

export const AUDIO_CACHE_NAME = "song-ideas-audio-v3";
const OBSOLETE_AUDIO_CACHE_NAMES = ["song-ideas-audio-v1", "song-ideas-audio-v2"];
export const AUDIO_SYNC_METADATA_KEY = "audioSyncStatus";
const EXCLUDED_SONG_STATUSES = new Set(["finished", "recorded", "abandoned"]);

function normalise(value) {
  return value == null ? "" : String(value).trim().toLowerCase();
}

export function sampleStatus(sample) {
  return sample.tags?.find((tag) => tag.category === "Sample Status")?.name ?? null;
}

export function songStatus(song) {
  return song?.tags?.find((tag) => tag.category === "Song Status")?.name ?? null;
}

export function shouldCacheSampleAudio(sample) {
  if (normalise(sampleStatus(sample)) === "redundant") return false;
  if (!sample.song) return true;
  return !EXCLUDED_SONG_STATUSES.has(normalise(songStatus(sample.song)));
}

export function eligibleAudioSamples(samples) {
  return samples.filter(shouldCacheSampleAudio);
}

function audioRequest(sample) {
  const path = samplesRepository.audioUrl(sample);

  return new Request(
    new URL(path, window.location.origin).href,
    {
      credentials: "same-origin",
    },
  );
}

function sampleIdFromAudioUrl(url) {
  const match = new URL(url, window.location.origin).pathname.match(/^\/api\/samples\/(\d+)\/audio$/);
  return match ? Number(match[1]) : null;
}

export async function deleteObsoleteAudioCaches() {
  if (!("caches" in window)) return;
  await Promise.all(
    OBSOLETE_AUDIO_CACHE_NAMES.map((cacheName) => caches.delete(cacheName)),
  );
}

export async function readCachedAudioSampleIds() {
  if (!("caches" in window)) return new Set();
  await deleteObsoleteAudioCaches();
  const cache = await caches.open(AUDIO_CACHE_NAME);
  const ids = (await cache.keys())
    .map((request) => sampleIdFromAudioUrl(request.url))
    .filter((id) => id !== null);
  return new Set(ids);
}

export async function isSampleAudioCached(sample) {
  if (!("caches" in window)) return false;
  await deleteObsoleteAudioCaches();
  const cache = await caches.open(AUDIO_CACHE_NAME);
  return Boolean(await cache.match(audioRequest(sample)));
}

async function cacheByteCount(cache, requests) {
  let bytes = 0;
  for (const request of requests) {
    const response = await cache.match(request);
    if (!response) continue;
    const length = Number(response.headers.get("content-length"));
    bytes += Number.isFinite(length) && length >= 0
      ? length
      : (await response.clone().blob()).size;
  }
  return bytes;
}

export async function readAudioSyncStatus() {
  return (await getMetadata(AUDIO_SYNC_METADATA_KEY)) ?? {
    state: "not-synced",
    requiredCount: 0,
    cachedCount: 0,
    failedCount: 0,
    bytes: 0,
    lastSuccessfulSync: null,
    failures: [],
  };
}

export async function syncOfflineAudio({ samples, onProgress, signal } = {}) {
  if (!("caches" in window)) {
    throw new Error("Audio caching is not supported by this browser.");
  }
  await deleteObsoleteAudioCaches();
  const sourceSamples = samples ?? (await readLibrarySnapshot()).samples;
  const eligible = eligibleAudioSamples(sourceSamples);
  const required = new Map(eligible.map((sample) => {
    const request = audioRequest(sample);
    return [request.url, { sample, request }];
  }));
  const cache = await caches.open(AUDIO_CACHE_NAME);
  for (const request of await cache.keys()) {
    if (!required.has(request.url)) await cache.delete(request);
  }

  let completed = 0;
  const failures = [];
  for (const { sample, request } of required.values()) {
    if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
    if (!(await cache.match(request))) {
      try {
        const response = await fetch(request, { signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        await cache.put(request, response.clone());
      } catch (error) {
        if (error?.name === "AbortError") throw error;
        failures.push({
          sampleId: sample.id,
          title: sample.title || sample.filename,
          message: error.message,
        });
      }
    }
    completed += 1;
    onProgress?.({ completed, total: required.size, failed: failures.length });
  }

  const cachedRequests = (await cache.keys()).filter((request) => required.has(request.url));
  const bytes = await cacheByteCount(cache, cachedRequests);
  const previous = await readAudioSyncStatus();
  const status = {
    state: failures.length === 0 ? "ready" : "incomplete",
    requiredCount: required.size,
    cachedCount: cachedRequests.length,
    failedCount: failures.length,
    bytes,
    lastSuccessfulSync:
      failures.length === 0 ? new Date().toISOString() : previous.lastSuccessfulSync,
    failures,
  };
  await setMetadata(AUDIO_SYNC_METADATA_KEY, status);
  return status;
}

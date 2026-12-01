import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  isSampleAudioCached,
  readAudioSyncStatus,
  readCachedAudioSampleIds,
  syncOfflineAudio,
} from "../data/audioSync";
import { readLibrarySnapshot } from "../data/db";
import { useServerStatus } from "./ServerStatusContext";
import { useStorageStatus } from "./StorageStatusContext";

const AudioSyncContext = createContext(null);

export function AudioSyncProvider({ children }) {
  const { serverAvailable } = useServerStatus();
  const { refresh: refreshStorageUsage } = useStorageStatus();
  const [status, setStatus] = useState({ state: "loading" });
  const [progress, setProgress] = useState(null);
  const [cachedAudioSampleIds, setCachedAudioSampleIds] = useState(() => new Set());
  const runningRef = useRef(false);
  const abortRef = useRef(null);

  const refreshAvailability = useCallback(async () => {
    const ids = await readCachedAudioSampleIds();
    setCachedAudioSampleIds(ids);
    return ids;
  }, []);

  const refreshStatus = useCallback(async () => {
    const [nextStatus] = await Promise.all([
      readAudioSyncStatus(),
      refreshAvailability(),
    ]);
    setStatus(nextStatus);
  }, [refreshAvailability]);

  const syncNow = useCallback(async ({ samples } = {}) => {
    if (!serverAvailable || runningRef.current) return null;
    runningRef.current = true;
    abortRef.current = new AbortController();
    setProgress({ completed: 0, total: samples?.length ?? 0, failed: 0 });
    setStatus((current) => ({ ...current, state: "syncing" }));
    try {
      const sourceSamples = samples ?? (await readLibrarySnapshot()).samples;
      const result = await syncOfflineAudio({
        samples: sourceSamples,
        signal: abortRef.current.signal,
        onProgress: setProgress,
      });
      setStatus(result);
      await Promise.all([refreshAvailability(), refreshStorageUsage()]);
      return result;
    } catch (error) {
      if (error?.name !== "AbortError") {
        setStatus((current) => ({
          ...current,
          state: "error",
          error: error.message,
        }));
      }
      return null;
    } finally {
      runningRef.current = false;
      abortRef.current = null;
      setProgress(null);
    }
  }, [refreshAvailability, refreshStorageUsage, serverAvailable]);


  const audioAvailable = useCallback(
    (sample) => serverAvailable || cachedAudioSampleIds.has(Number(sample.id)),
    [cachedAudioSampleIds, serverAvailable],
  );

  const ensureAudioAvailable = useCallback(async (sample) => {
    if (serverAvailable || cachedAudioSampleIds.has(Number(sample.id))) return true;
    const cached = await isSampleAudioCached(sample);
    if (cached) {
      setCachedAudioSampleIds((current) => new Set(current).add(Number(sample.id)));
    }
    return cached;
  }, [cachedAudioSampleIds, serverAvailable]);

  useEffect(() => {
    refreshStatus();
    return () => abortRef.current?.abort();
  }, [refreshStatus]);

  useEffect(() => {
    function handleLibrarySynced(event) {
      if (serverAvailable) syncNow({ samples: event.detail.samples });
    }
    window.addEventListener("song-ideas:library-synced", handleLibrarySynced);
    return () => window.removeEventListener("song-ideas:library-synced", handleLibrarySynced);
  }, [serverAvailable, syncNow]);

  const value = useMemo(
    () => ({
      ...status,
      progress,
      cachedAudioSampleIds,
      audioAvailable,
      ensureAudioAvailable,
      syncNow,
      refreshStatus,
    }),
    [
      status,
      progress,
      cachedAudioSampleIds,
      audioAvailable,
      ensureAudioAvailable,
      syncNow,
      refreshStatus,
    ],
  );

  return <AudioSyncContext.Provider value={value}>{children}</AudioSyncContext.Provider>;
}

export function useAudioSync() {
  const context = useContext(AudioSyncContext);
  if (!context) throw new Error("useAudioSync must be used inside AudioSyncProvider");
  return context;
}

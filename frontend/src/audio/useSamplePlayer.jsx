import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { samplesRepository } from "../data/samplesRepository";
import { useAudioSync } from "../context/AudioSyncContext";
import { useServerStatus } from "../context/ServerStatusContext";
import { effectivePreviewRange } from "./previewRange";
import {
  applyGainSmoothly,
  normalisationLinearGain,
} from "./normalisation";

const AudioPlayerContext = createContext(null);
const NORMALISATION_ENABLED_KEY = "normalisationEnabled";

export function readNormalisationPreference() {
  try {
    const stored = localStorage.getItem(NORMALISATION_ENABLED_KEY);
    return stored === null ? true : stored === "true";
  } catch (error) {
    console.error("Unable to read volume normalisation preference", error);
    return true;
  }
}

export function AudioPlayerProvider({ children }) {
  const { ensureAudioAvailable } = useAudioSync();
  const { normalisation } = useServerStatus();
  const audioRef = useRef(null);
  const audioContextRef = useRef(null);
  const sourceNodeRef = useRef(null);
  const gainNodeRef = useRef(null);
  const sampleRef = useRef(null);
  const rangeRef = useRef([0, null]);
  const [playingSampleId, setPlayingSampleId] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState(null);
  const [normalisationEnabled, setNormalisationEnabledState] = useState(
    readNormalisationPreference,
  );

  const updateGain = useCallback((sample = sampleRef.current) => {
    applyGainSmoothly(
      gainNodeRef.current,
      audioContextRef.current,
      normalisationLinearGain(sample, normalisation, normalisationEnabled),
    );
  }, [normalisation, normalisationEnabled]);

  const ensureAudioGraph = useCallback(async () => {
    const audio = audioRef.current;
    if (!audio || sourceNodeRef.current) {
      if (audioContextRef.current?.state === "suspended") {
        await audioContextRef.current.resume();
      }
      return true;
    }
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) {
      setError("Audio normalisation is unavailable in this browser.");
      return true;
    }
    try {
      const context = new AudioContext();
      const source = context.createMediaElementSource(audio);
      const gain = context.createGain();
      source.connect(gain);
      gain.connect(context.destination);
      audioContextRef.current = context;
      sourceNodeRef.current = source;
      gainNodeRef.current = gain;
      if (context.state === "suspended") await context.resume();
      updateGain();
      return true;
    } catch (graphError) {
      setError(`Audio setup failed: ${graphError.message}`);
      return true;
    }
  }, [updateGain]);

  const load = useCallback(async (sample, requestedTime) => {
    if (!(await ensureAudioAvailable(sample))) return false;
    const audio = audioRef.current;
    if (!audio) return false;
    const [start, end] = effectivePreviewRange(sample);
    rangeRef.current = [start, end];
    sampleRef.current = sample;
    const time = Math.min(end, Math.max(start, requestedTime ?? start));
    setPlayingSampleId(sample.id);
    setDuration(Number(sample.duration_seconds) || 0);
    setCurrentTime(time);
    audio.src = samplesRepository.audioUrl(sample);
    audio.load();
    audio.currentTime = time;
    updateGain(sample);
    return true;
  }, [ensureAudioAvailable, updateGain]);

  const playOrToggle = useCallback(async (sample) => {
    setError(null);
    const audio = audioRef.current;
    if (!audio) return false;
    if (playingSampleId !== sample.id && !(await load(sample))) return false;
    if (playingSampleId === sample.id) sampleRef.current = sample;
    if (!(await ensureAudioGraph())) return false;
    updateGain(sample);
    rangeRef.current = effectivePreviewRange(sample);
    const [start, end] = rangeRef.current;
    if (audio.paused && (audio.currentTime < start || audio.currentTime >= end)) {
      audio.currentTime = start;
      setCurrentTime(start);
    }
    try {
      if (audio.paused) await audio.play();
      else audio.pause();
      return true;
    } catch (playbackError) {
      setError(`Audio playback failed: ${playbackError.message}`);
      return false;
    }
  }, [ensureAudioGraph, load, playingSampleId, updateGain]);

  const seek = useCallback(async (sample, requestedTime) => {
    const audio = audioRef.current;
    if (!audio) return false;
    if (playingSampleId !== sample.id) return load(sample, requestedTime);
    const [start, end] = rangeRef.current;
    const time = Math.min(end, Math.max(start, Number(requestedTime) || start));
    audio.currentTime = time;
    setCurrentTime(time);
    return true;
  }, [load, playingSampleId]);

  const updatePreviewRange = useCallback((sample) => {
    if (playingSampleId !== sample.id) return;
    const audio = audioRef.current;
    const [start, end] = effectivePreviewRange(sample);
    rangeRef.current = [start, end];
    if (!audio) return;
    if (audio.currentTime < start) audio.currentTime = start;
    if (audio.currentTime > end) {
      audio.currentTime = end;
      audio.pause();
    }
    setCurrentTime(audio.currentTime);
  }, [playingSampleId]);

  const getCurrentTime = useCallback(() => (
    audioRef.current?.currentTime ?? currentTime
  ), [currentTime]);

  const stop = useCallback(() => {
    audioRef.current?.pause();
    rangeRef.current = [0, null];
    setPlayingSampleId(null);
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    sampleRef.current = null;
  }, []);

  const stopAtRegionStart = useCallback(async (sample) => {
    const audio = audioRef.current;
    if (!audio) return false;
    if (playingSampleId !== sample.id && !(await load(sample))) return false;
    const [start] = effectivePreviewRange(sample);
    rangeRef.current = [
      start,
      effectivePreviewRange(sample)[1],
    ];
    sampleRef.current = sample;
    audio.pause();
    audio.currentTime = start;
    setPlayingSampleId(sample.id);
    setIsPlaying(false);
    setCurrentTime(start);
    return true;
  }, [load, playingSampleId]);

  const setNormalisationEnabled = useCallback((enabled) => {
    const next = Boolean(enabled);
    setNormalisationEnabledState(next);
    try {
      localStorage.setItem(NORMALISATION_ENABLED_KEY, String(next));
    } catch (storageError) {
      console.error(
        "Unable to save volume normalisation preference",
        storageError,
      );
    }
  }, []);

  useEffect(() => {
    updateGain();
  }, [updateGain]);

  const value = useMemo(() => ({
    playingSampleId, isPlaying, currentTime, duration, error,
    playOrToggle, seek, updatePreviewRange, getCurrentTime, stop,
    stopAtRegionStart,
    normalisationEnabled,
    setNormalisationEnabled,
  }), [
    currentTime,
    duration,
    error,
    getCurrentTime,
    isPlaying,
    normalisationEnabled,
    playOrToggle,
    playingSampleId,
    seek,
    setNormalisationEnabled,
    stop,
    stopAtRegionStart,
    updatePreviewRange,
  ]);

  return <AudioPlayerContext.Provider value={value}>
    {children}
    <audio ref={audioRef}
      onPlay={() => setIsPlaying(true)}
      onPause={() => setIsPlaying(false)}
      onLoadedMetadata={(event) => setDuration(event.currentTarget.duration || 0)}
      onTimeUpdate={(event) => {
        const audio = event.currentTarget;
        const [start, end] = rangeRef.current;
        if (start != null && audio.currentTime < start) {
          audio.currentTime = start;
          setCurrentTime(start);
          return;
        }
        setCurrentTime(audio.currentTime);
        if (end != null && audio.currentTime >= end) {
          audio.pause();
          audio.currentTime = end;
          setCurrentTime(end);
        }
      }}
      onEnded={() => setIsPlaying(false)} />
  </AudioPlayerContext.Provider>;
}

export function useSamplePlayer() {
  const value = useContext(AudioPlayerContext);
  if (!value) throw new Error("useSamplePlayer must be used within AudioPlayerProvider");
  return value;
}

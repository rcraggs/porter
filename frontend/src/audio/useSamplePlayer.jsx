import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { samplesRepository } from "../data/samplesRepository";
import { useAudioSync } from "../context/AudioSyncContext";
import { effectivePreviewRange } from "./previewRange";

const AudioPlayerContext = createContext(null);

export function AudioPlayerProvider({ children }) {
  const { ensureAudioAvailable } = useAudioSync();
  const audioRef = useRef(null);
  const rangeRef = useRef([0, null]);
  const [playingSampleId, setPlayingSampleId] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState(null);

  const load = useCallback(async (sample, requestedTime) => {
    if (!(await ensureAudioAvailable(sample))) return false;
    const audio = audioRef.current;
    if (!audio) return false;
    const [start, end] = effectivePreviewRange(sample);
    rangeRef.current = [start, end];
    const time = Math.min(end, Math.max(start, requestedTime ?? start));
    setPlayingSampleId(sample.id);
    setDuration(Number(sample.duration_seconds) || 0);
    setCurrentTime(time);
    audio.src = samplesRepository.audioUrl(sample);
    audio.load();
    audio.currentTime = time;
    return true;
  }, [ensureAudioAvailable]);

  const playOrToggle = useCallback(async (sample) => {
    setError(null);
    const audio = audioRef.current;
    if (!audio) return false;
    if (playingSampleId !== sample.id && !(await load(sample))) return false;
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
  }, [load, playingSampleId]);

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
  }, []);

  const value = useMemo(() => ({
    playingSampleId, isPlaying, currentTime, duration, error,
    playOrToggle, seek, updatePreviewRange, getCurrentTime, stop,
  }), [currentTime, duration, error, getCurrentTime, isPlaying, playOrToggle, playingSampleId, seek, stop, updatePreviewRange]);

  return <AudioPlayerContext.Provider value={value}>
    {children}
    <audio ref={audioRef}
      onPlay={() => setIsPlaying(true)}
      onPause={() => setIsPlaying(false)}
      onLoadedMetadata={(event) => setDuration(event.currentTarget.duration || 0)}
      onTimeUpdate={(event) => {
        const audio = event.currentTarget;
        const [, end] = rangeRef.current;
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

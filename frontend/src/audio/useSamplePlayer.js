import { useCallback, useRef, useState } from "react";
import { samplesRepository } from "../data/samplesRepository";

export function useSamplePlayer({ ensureAudioAvailable, onError, beforePlay }) {
  const audioRef = useRef(null);
  const previewEndRef = useRef(null);
  const [playingSampleId, setPlayingSampleId] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);

  const reportPlaybackError = useCallback((error) => {
    onError?.(`Audio playback failed: ${error.message}`);
  }, [onError]);

  const stop = useCallback(() => {
    const audio = audioRef.current;
    if (audio && !audio.paused) audio.pause();
    previewEndRef.current = null;
    setIsPlaying(false);
    setPlayingSampleId(null);
  }, []);

  const playOrToggle = useCallback(async (sample) => {
    if (!(await ensureAudioAvailable(sample))) return false;

    beforePlay?.();
    const audio = audioRef.current;
    if (!audio) return false;

    if (playingSampleId === sample.id) {
      if (audio.paused) audio.play().catch(reportPlaybackError);
      else audio.pause();
      return true;
    }

    previewEndRef.current = sample.preview_end_seconds
      ?? sample.duration_seconds
      ?? null;

    setPlayingSampleId(sample.id);
    setIsPlaying(false);
    audio.src = samplesRepository.audioUrl(sample);
    audio.load();
    audio.currentTime = sample.preview_start_seconds
      ?? sample.music_start_seconds
      ?? 0;
    audio.play().catch(reportPlaybackError);
    return true;
  }, [beforePlay, ensureAudioAvailable, playingSampleId, reportPlaybackError]);

  const audioProps = {
    onPlay: () => setIsPlaying(true),
    onPause: () => setIsPlaying(false),
    onTimeUpdate: (event) => {
      const end = previewEndRef.current;
      if (end != null && event.currentTarget.currentTime >= end) {
        event.currentTarget.pause();
        setIsPlaying(false);
        setPlayingSampleId(null);
      }
    },
    onEnded: () => {
      setIsPlaying(false);
      setPlayingSampleId(null);
    },
  };

  return {
    audioRef,
    playingSampleId,
    isPlaying,
    playOrToggle,
    stop,
    audioProps,
  };
}

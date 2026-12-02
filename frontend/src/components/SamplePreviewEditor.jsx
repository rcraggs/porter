import { ActionIcon, Group, Stack, Text } from "@mantine/core";
import {
  IconArrowAutofitRight,
  IconCaretLeftRight,
  IconPlayerPause,
  IconPlayerPlay,
} from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import RegionsPlugin from "wavesurfer.js/dist/plugins/regions.esm.js";

const MIN_PREVIEW_SECONDS = 0.25;

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}

function roundTime(value) {
  return Math.round(value * 1000) / 1000;
}

function effectiveRange(sample, duration) {
  const maximumStart = Math.max(0, duration - MIN_PREVIEW_SECONDS);
  const start = clamp(
    sample.preview_start_seconds ?? sample.music_start_seconds ?? 0,
    0,
    maximumStart,
  );
  const end = clamp(
    sample.preview_end_seconds ?? duration,
    start + MIN_PREVIEW_SECONDS,
    duration,
  );
  return [roundTime(start), roundTime(end)];
}

export default function SamplePreviewEditor({
  sample,
  saving,
  onUpdate,
  onPlaybackStart,
  stopPlaybackToken = 0,
}) {
  const containerRef = useRef(null);
  const wavesurferRef = useRef(null);
  const regionRef = useRef(null);
  const applyingExternalRangeRef = useRef(false);
  const mountedSampleIdRef = useRef(null);
  const onUpdateRef = useRef(onUpdate);
  const sampleRef = useRef(sample);
  const onPlaybackStartRef = useRef(onPlaybackStart);
  const duration = Number(sample.duration_seconds) || 0;
  const [range, setRange] = useState(() => effectiveRange(sample, duration));
  const [ready, setReady] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [saveError, setSaveError] = useState(null);

  useEffect(() => {
    onUpdateRef.current = onUpdate;
  }, [onUpdate]);

  useEffect(() => {
    sampleRef.current = sample;
  }, [sample]);

  useEffect(() => {
    onPlaybackStartRef.current = onPlaybackStart;
  }, [onPlaybackStart]);

  useEffect(() => {
    wavesurferRef.current?.pause();
  }, [stopPlaybackToken]);

  useEffect(() => {
    if (!containerRef.current || duration <= 0) return undefined;

    let disposed = false;
    const mountedSampleId = sample.id;
    mountedSampleIdRef.current = mountedSampleId;
    setReady(false);
    setPlaying(false);
    setSaveError(null);

    console.log("Creating sample preview", {
      id: sample.id,
      filename: sample.filename,
      audioUrl: sample.audio_url,
      duration: sample.duration_seconds,
    });

    const regions = RegionsPlugin.create();
    const wavesurfer = WaveSurfer.create({
      container: containerRef.current,
      url: sample.audio_url,
      height: 58,
      waveColor: "#a7a7a3",
      progressColor: "#0f62fe",
      cursorColor: "#151515",
      cursorWidth: 1,
      normalize: true,
      barWidth: 2,
      barGap: 1,
      barRadius: 0,
      plugins: [regions],
    });

    wavesurferRef.current = wavesurfer;

    wavesurfer.on("ready", () => {
      if (disposed || mountedSampleIdRef.current !== mountedSampleId) return;

      const nextRange = effectiveRange(
        sampleRef.current,
        duration,
      );
      regions.clearRegions();
      regionRef.current = regions.addRegion({
        start: nextRange[0],
        end: nextRange[1],
        color: "rgba(15, 98, 254, 0.18)",
        drag: true,
        resize: true,
        minLength: MIN_PREVIEW_SECONDS,
        maxLength: duration,
      });
      setRange(nextRange);
      setReady(true);
    });

    wavesurfer.on("play", () => {
      if (disposed) return;
      setPlaying(true);
      onPlaybackStartRef.current?.();
    });
    wavesurfer.on("pause", () => {
      if (!disposed) setPlaying(false);
    });
    wavesurfer.on("finish", () => {
      if (!disposed) setPlaying(false);
    });

    regions.on("region-update", (region) => {
      if (disposed || applyingExternalRangeRef.current) return;
      setRange([roundTime(region.start), roundTime(region.end)]);
    });

    regions.on("region-updated", async (region) => {
      if (
        disposed ||
        applyingExternalRangeRef.current ||
        mountedSampleIdRef.current !== mountedSampleId
      ) {
        return;
      }

      const nextRange = [
        roundTime(clamp(
          region.start,
          0,
          Math.max(0, duration - MIN_PREVIEW_SECONDS),
        )),
        roundTime(clamp(
          region.end,
          MIN_PREVIEW_SECONDS,
          duration,
        )),
      ];
      setRange(nextRange);
      setSaveError(null);

      try {
        await onUpdateRef.current(mountedSampleId, {
          preview_start_seconds: nextRange[0],
          preview_end_seconds: nextRange[1],
        });
      } catch {
        if (disposed) return;
        setSaveError("Preview range could not be saved.");
        const restoredRange = effectiveRange(
          sampleRef.current,
          duration,
        );
        setRange(restoredRange);
        applyingExternalRangeRef.current = true;
        region.setOptions({
          start: restoredRange[0],
          end: restoredRange[1],
        });
        applyingExternalRangeRef.current = false;
      }
    });

    regions.on("region-clicked", (region, event) => {
      if (disposed) return;
      event.stopPropagation();
      region.play();
    });

    return () => {
      disposed = true;
      wavesurfer.pause();
      wavesurfer.destroy();
      if (wavesurferRef.current === wavesurfer) {
        wavesurferRef.current = null;
      }
      regionRef.current = null;
      if (mountedSampleIdRef.current === mountedSampleId) {
        mountedSampleIdRef.current = null;
      }
    };
  }, [sample.id, sample.audio_url, duration]);

  useEffect(() => {
    if (!ready || mountedSampleIdRef.current !== sample.id || !regionRef.current) {
      return;
    }

    const nextRange = effectiveRange(sample, duration);
    const sameRange =
      Math.abs(nextRange[0] - range[0]) < 0.001 &&
      Math.abs(nextRange[1] - range[1]) < 0.001;
    if (sameRange) return;

    applyingExternalRangeRef.current = true;
    regionRef.current.setOptions({
      start: nextRange[0],
      end: nextRange[1],
    });
    applyingExternalRangeRef.current = false;
    setRange(nextRange);
    }, [
      ready,
      sample.id,
      sample.preview_start_seconds,
      sample.preview_end_seconds,
      sample.music_start_seconds,
      duration,
    ]);

  function playFromStart() {
    const wavesurfer = wavesurferRef.current;
    if (!wavesurfer) return;
    if (playing) {
      wavesurfer.pause();
      return;
    }
    wavesurfer.setTime(0);
    wavesurfer.play();
  }

  function playPreview() {
    const wavesurfer = wavesurferRef.current;
    const region = regionRef.current;
    if (!wavesurfer || !region) return;
    if (playing) wavesurfer.pause();
    else region.play();
  }

  async function resetRange() {
    const nextRange = effectiveRange(
      {
        ...sampleRef.current,
        preview_start_seconds: null,
        preview_end_seconds: null,
      },
      duration,
    );

    setSaveError(null);
    applyingExternalRangeRef.current = true;
    regionRef.current?.setOptions({
      start: nextRange[0],
      end: nextRange[1],
    });
    applyingExternalRangeRef.current = false;
    setRange(nextRange);

    try {
      await onUpdateRef.current(sample.id, {
        preview_start_seconds: null,
        preview_end_seconds: null,
      });
    } catch {
      setSaveError("Preview range could not be reset.");
    }
  }

  if (duration <= 0) {
    return (
      <Text size="sm" c="dimmed">
        A waveform cannot be shown because this sample has no known duration.
      </Text>
    );
  }

  return (
    <Stack gap={4}>
      <Group align="center" gap="xs" wrap="nowrap">
        <Stack gap={2} justify="center">
          <ActionIcon
            variant="subtle"
            radius="xl"
            disabled={!ready || saving}
            onClick={playPreview}
            aria-label={playing ? "Pause" : "Play preview"}
            title={playing ? "Pause" : "Play selected preview"}
          >
            {playing ? (
              <IconPlayerPause size={18} />
            ) : (
              <IconPlayerPlay size={18} />
            )}
          </ActionIcon>
          <ActionIcon
            variant="subtle"
            radius="xl"
            disabled={!ready || saving}
            onClick={playFromStart}
            aria-label="Play from start"
            title="Play full sample from start"
          >
            <IconArrowAutofitRight size={18} />
          </ActionIcon>
          <ActionIcon
            variant="subtle"
            radius="xl"
            disabled={!ready || saving}
            onClick={resetRange}
            aria-label="Reset preview range"
            title="Reset preview range"
          >
            <IconCaretLeftRight size={18} />
          </ActionIcon>
        </Stack>

        <div
          ref={containerRef}
          style={{
            border: "1px solid #a7a7a3",
            background: "#fff",
            height: 58,
            minHeight: 58,
            maxHeight: 58,
            overflow: "hidden",
            flex: 1,
            minWidth: 0,
          }}
        />
      </Group>

      {saveError && <Text size="xs" c="red">{saveError}</Text>}
    </Stack>
  );
}

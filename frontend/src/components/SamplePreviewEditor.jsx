import {
  ActionIcon,
  Group,
  Stack,
  Text,
} from "@mantine/core";
import {
  IconArrowAutofitRightFilled,
  IconCaretLeftRightFilled,
  IconPlayerPause,
  IconPlayerPlayFilled,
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

function formatTime(seconds) {
  const safe = Math.max(0, Number(seconds) || 0);
  const minutes = Math.floor(safe / 60);
  const remainder = (safe % 60).toFixed(1).padStart(4, "0");
  return `${minutes}:${remainder}`;
}

function effectiveRange(sample, duration) {
  const maximumStart = Math.max(0, duration - MIN_PREVIEW_SECONDS);
  const start = clamp(
    sample.preview_start_seconds
      ?? sample.music_start_seconds
      ?? 0,
    0,
    maximumStart
  );
  const end = clamp(
    sample.preview_end_seconds ?? duration,
    start + MIN_PREVIEW_SECONDS,
    duration
  );

  return [roundTime(start), roundTime(end)];
}

export default function SamplePreviewEditor({
  sample,
  saving,
  onUpdate,
}) {
  const containerRef = useRef(null);
  const wavesurferRef = useRef(null);
  const regionRef = useRef(null);
  const applyingExternalRangeRef = useRef(false);
  const mountedSampleIdRef = useRef(null);
  const onUpdateRef = useRef(onUpdate);
  const sampleRef = useRef(sample);

  const duration = Number(sample.duration_seconds) || 0;
  const [range, setRange] = useState(() =>
    effectiveRange(sample, duration)
  );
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
    if (!containerRef.current || duration <= 0) {
      return undefined;
    }

    mountedSampleIdRef.current = sample.id;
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
      const nextRange = effectiveRange(sample, wavesurfer.getDuration());
      regions.clearRegions();
      regionRef.current = regions.addRegion({
        start: nextRange[0],
        end: nextRange[1],
        color: "rgba(15, 98, 254, 0.18)",
        drag: true,
        resize: true,
        minLength: MIN_PREVIEW_SECONDS,
      });
      setRange(nextRange);
      setReady(true);
    });

    wavesurfer.on("play", () => setPlaying(true));
    wavesurfer.on("pause", () => setPlaying(false));
    wavesurfer.on("finish", () => setPlaying(false));

    regions.on("region-update", (region) => {
      if (applyingExternalRangeRef.current) return;
      setRange([
        roundTime(region.start),
        roundTime(region.end),
      ]);
    });

    regions.on("region-updated", async (region) => {
      if (applyingExternalRangeRef.current) return;

      const nextRange = [
        roundTime(region.start),
        roundTime(region.end),
      ];
      setRange(nextRange);
      setSaveError(null);

      try {
        await onUpdateRef.current(sample.id, {
          preview_start_seconds: nextRange[0],
          preview_end_seconds: nextRange[1],
        });
      } catch {
        setSaveError("Preview range could not be saved.");
        const restoredRange = effectiveRange(sampleRef.current, duration);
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
      event.stopPropagation();
      region.play();
    });

    return () => {
      wavesurfer.destroy();
      wavesurferRef.current = null;
      regionRef.current = null;
      mountedSampleIdRef.current = null;
      setReady(false);
      setPlaying(false);
    };
  }, [sample.id, sample.audio_url, duration]);

  // Keep the waveform aligned with values returned by the API or loaded later.
  useEffect(() => {
    if (
      !ready
      || mountedSampleIdRef.current !== sample.id
      || !regionRef.current
    ) {
      return;
    }

    const nextRange = effectiveRange(sample, duration);
    const sameRange = (
      Math.abs(nextRange[0] - range[0]) < 0.001
      && Math.abs(nextRange[1] - range[1]) < 0.001
    );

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

    if (playing) {
      wavesurfer.pause();
    } else {
      region.play();
    }
  }

  async function resetRange() {
    const nextRange = effectiveRange(
      {
        ...sampleRef.current,
        preview_start_seconds: null,
        preview_end_seconds: null,
      },
      duration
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
    <Stack gap="xs">
      <Group align="center" gap="xs" wrap="nowrap">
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
              <IconPlayerPlayFilled size={18} />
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
            <IconArrowAutofitRightFilled size={18} />
          </ActionIcon>

          <ActionIcon
            variant="subtle"
            radius="xl"
            disabled={!ready || saving}
            onClick={resetRange}
            aria-label="Reset preview range"
            title="Reset to detected music start and full duration"
          >
            <IconCaretLeftRightFilled size={18} />
          </ActionIcon>
        </Stack>
      </Group>

      {saveError && (
        <Text size="xs" c="red">{saveError}</Text>
      )}
    </Stack>
  );
}

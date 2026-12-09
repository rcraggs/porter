import { ActionIcon, Group, Stack, Text } from "@mantine/core";
import {
  IconCaretLeftRight,
  IconPlayerPause,
  IconPlayerPlay,
  IconSpeakerphone,
  IconPlayerStop,
} from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import RegionsPlugin from "wavesurfer.js/dist/plugins/regions.esm.js";
import { samplesRepository } from "../data/samplesRepository";
import { useSamplePlayer } from "../audio/useSamplePlayer";
import { effectivePreviewRange, rangesEqual, roundPreviewTime } from "../audio/previewRange";

export function hasValidLoudness(sample) {
  return sample?.loudness_lufs != null
    && Number.isFinite(Number(sample.loudness_lufs));
}

export default function SamplePreviewEditor({ sample, saving, onUpdate }) {
  const player = useSamplePlayer();
  const containerRef = useRef(null);
  const waveRef = useRef(null);
  const regionRef = useRef(null);
  const externalRef = useRef(false);
  const sampleRef = useRef(sample);
  const updateRef = useRef(onUpdate);
  const [range, setRange] = useState(() => effectivePreviewRange(sample));
  const [ready, setReady] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const active = player.playingSampleId === sample.id;
  const duration = Number(sample.duration_seconds) || 0;

  useEffect(() => { sampleRef.current = sample; }, [sample]);
  useEffect(() => { updateRef.current = onUpdate; }, [onUpdate]);

  useEffect(() => {
    if (!containerRef.current || duration <= 0) return undefined;
    const regions = RegionsPlugin.create();
    const wave = WaveSurfer.create({
      container: containerRef.current,
      url: samplesRepository.audioUrl(sample),

      height: 75,
      waveColor: "#1c7ed6",
      progressColor: "#1666ac",
      cursorColor: "#393b1e",
      cursorWidth: 2,

      normalize: true,
      barWidth: 3,
      barGap: 2,
      barRadius: 2,
      barMinHeight: 2,

      plugins: [regions],

    });
    waveRef.current = wave;
    wave.on("ready", () => {
      const next = effectivePreviewRange(sample);
      regionRef.current = regions.addRegion({
        start: next[0], end: next[1], color: "#921cd61d",
        drag: true, resize: true, minLength: 0.25,
      });
      setRange(next);
      setReady(true);
      if (player.playingSampleId === sample.id) wave.setTime(player.currentTime);
    });
    wave.on("interaction", (time) => player.seek(sampleRef.current, time));
    regions.on("region-clicked", (region, event) => {
      event.stopPropagation();
      player.seek(sampleRef.current, region.start);
    });
    regions.on("region-update", (region) => {
      if (!externalRef.current) setRange([roundPreviewTime(region.start), roundPreviewTime(region.end)]);
    });
    regions.on("region-updated", async (region) => {
      if (externalRef.current) return;
      const next = [roundPreviewTime(region.start), roundPreviewTime(region.end)];
      setRange(next);
      setSaveError(null);
      try {
        const updated = await updateRef.current(sample.id, {
          preview_start_seconds: next[0], preview_end_seconds: next[1],
        });
        player.updatePreviewRange(updated ?? { ...sampleRef.current,
          preview_start_seconds: next[0], preview_end_seconds: next[1] });
      } catch {
        setSaveError("Preview range could not be saved.");
      }
    });
    return () => { wave.destroy(); waveRef.current = null; regionRef.current = null; };
  }, [sample.id, sample.audio_version, duration]);

  useEffect(() => {
    if (!ready || !active || !waveRef.current) return undefined;

    if (!player.isPlaying) {
      waveRef.current.setTime(player.currentTime);
      return undefined;
    }

    let frameId;
    const updatePlayhead = () => {
      waveRef.current?.setTime(player.getCurrentTime());
      frameId = requestAnimationFrame(updatePlayhead);
    };
    frameId = requestAnimationFrame(updatePlayhead);

    return () => cancelAnimationFrame(frameId);
  }, [active, player.currentTime, player.isPlaying, ready]);

  useEffect(() => {
    if (!ready || !regionRef.current) return;
    const next = effectivePreviewRange(sample);
    if (rangesEqual(next, range)) return;
    externalRef.current = true;
    regionRef.current.setOptions({ start: next[0], end: next[1] });
    externalRef.current = false;
    setRange(next);
    player.updatePreviewRange(sample);
  }, [duration, ready, sample.preview_end_seconds, sample.preview_start_seconds]);

  async function resetRange() {
    setSaveError(null);
    try {
      const updated = await updateRef.current(sample.id, {
        preview_start_seconds: null, preview_end_seconds: null,
      });
      const nextSample = updated ?? { ...sampleRef.current,
        preview_start_seconds: null, preview_end_seconds: null };
      const next = effectivePreviewRange(nextSample);
      externalRef.current = true;
      regionRef.current?.setOptions({ start: next[0], end: next[1] });
      externalRef.current = false;
      setRange(next);
      player.updatePreviewRange(nextSample);
    } catch { setSaveError("Preview range could not be reset."); }
  }

  if (duration <= 0) return <Text size="sm" c="dimmed">A waveform cannot be shown because this sample has no known duration.</Text>;
  return <Stack gap={4}>
    <Group align="center" gap="xs" wrap="nowrap" className="sample-preview-controls">
      <div className="sample-preview-secondary-controls">
        <ActionIcon
          variant="light"
          color="blue"
          radius="xl"
          size={44}
          disabled={!ready || saving}
          onClick={() => player.stopAtRegionStart(sample)}
          aria-label="Stop and return to preview start"
          title="Stop and return to preview start"
        >
          <IconPlayerStop size={22} />
        </ActionIcon>
        <ActionIcon
          variant="light"
          color="blue"
          radius="xl"
          size={44}
          disabled={!ready || saving}
          onClick={resetRange} aria-label="Reset preview range" title="Reset preview range">
          <IconCaretLeftRight size={22} />
        </ActionIcon>
      </div>
      <ActionIcon
        variant="filled"
        color="blue"
        radius="xl"
        size={72}
        disabled={!ready || saving}
        onClick={() => player.playOrToggle(sample)}
        aria-label={active && player.isPlaying ? "Pause" : "Play preview"}
        className="sample-preview-play"
      >
        {active && player.isPlaying
          ? <IconPlayerPause size={34} />
          : <IconPlayerPlay size={34} />}
      </ActionIcon>
      <div ref={containerRef} style={{ border: "1px solid #a7a7a3", background: "#fff",
        height: 80, overflow: "hidden", flex: 1, minWidth: 0 }} />
    </Group>
    {saveError && <Text size="xs" c="red">{saveError}</Text>}
  </Stack>;
}

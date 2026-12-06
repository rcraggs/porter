import { ActionIcon, Group, Text } from "@mantine/core";
import {
  IconDeviceFloppy,
  IconHandFinger,
  IconRotate,
} from "@tabler/icons-react";
import { useRef, useState } from "react";
import { calculateTapBpm, closestBpmOption } from "../audio/tapTempo";

const MAX_INTERVALS = 7;
const NEW_MEASUREMENT_GAP_MS = 3000;

export default function TapTempo({ options, onApply, disabled = false }) {
  const lastTapRef = useRef(null);
  const intervalsRef = useRef([]);
  const [bpm, setBpm] = useState(null);
  const [pressed, setPressed] = useState(false);

  function reset() {
    lastTapRef.current = null;
    intervalsRef.current = [];
    setBpm(null);
  }

  function tap() {
    const now = performance.now();
    const previous = lastTapRef.current;
    lastTapRef.current = now;
    if (previous == null || now - previous > NEW_MEASUREMENT_GAP_MS) {
      intervalsRef.current = [];
      setBpm(null);
      return;
    }
    intervalsRef.current = [
      ...intervalsRef.current.slice(-(MAX_INTERVALS - 1)),
      now - previous,
    ];
    setBpm(calculateTapBpm(intervalsRef.current));
  }

  return (
    <Group className="tap-tempo-controls" gap="xs" wrap="nowrap">
      <button
        type="button"
        className={`tap-tempo-button ${pressed ? "is-pressed" : ""}`}
        disabled={disabled}
        aria-label="Tap tempo"
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture?.(event.pointerId);
          setPressed(true);
          tap();
        }}
        onPointerUp={() => setPressed(false)}
        onPointerCancel={() => setPressed(false)}
        onPointerLeave={() => setPressed(false)}
      >
        <IconHandFinger size={20} />
        <span>Tap</span>
      </button>
      <ActionIcon
        size={36}
        variant="subtle"
        aria-label="Reset tap tempo"
        title="Reset tap tempo"
        disabled={disabled || bpm == null}
        onClick={reset}
      >
        <IconRotate size={18} />
      </ActionIcon>
      <ActionIcon
        size={36}
        variant="light"
        color="blue"
        aria-label="Save tapped BPM"
        title="Save tapped BPM"
        disabled={disabled || bpm == null}
        onClick={() => {
          const selected = closestBpmOption(bpm, options);
          if (selected != null) onApply(selected);
        }}
      >
        <IconDeviceFloppy size={18} />
      </ActionIcon>
      <Text fw={700} aria-live="polite" className="tap-tempo-value">
        {bpm == null ? "--" : `${bpm.toFixed(1)} BPM`}
      </Text>
    </Group>
  );
}

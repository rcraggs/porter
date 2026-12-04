import { ActionIcon, Group, Text } from "@mantine/core";
import {
  IconArrowRight,
  IconHandFinger,
  IconRotate,
} from "@tabler/icons-react";
import { useRef, useState } from "react";
import {
  calculateTapBpm,
  closestBpmOption,
} from "../audio/tapTempo";

const MAX_INTERVALS = 7;
const NEW_MEASUREMENT_GAP_MS = 3000;

export default function TapTempo({
  options,
  onApply,
  onActiveChange,
  disabled = false,
}) {
  const lastTapRef = useRef(null);
  const intervalsRef = useRef([]);
  const [bpm, setBpm] = useState(null);
  const [pressed, setPressed] = useState(false);
  const [hasTap, setHasTap] = useState(false);

  function reset() {
    lastTapRef.current = null;
    intervalsRef.current = [];
    setBpm(null);
    setHasTap(false);
    onActiveChange?.(false);
  }

  function tap() {
    const now = performance.now();
    const previous = lastTapRef.current;
    lastTapRef.current = now;
    setHasTap(true);
    onActiveChange?.(true);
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
    <Group
      className="tap-tempo-controls"
      gap={4}
      wrap="nowrap"
      align="flex-end"
    >
      <ActionIcon
        className="tap-tempo-action"
        size={36}
        variant={pressed ? "filled" : "light"}
        color="violet"
        disabled={disabled}
        aria-label="Tap tempo"
        title="Tap tempo"
        onPointerDown={(event) => {
          setPressed(true);
          event.currentTarget.setPointerCapture?.(event.pointerId);
          tap();
        }}
        onPointerUp={() => setPressed(false)}
        onPointerCancel={() => setPressed(false)}
        onPointerLeave={() => setPressed(false)}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            setPressed(true);
            tap();
          }
        }}
        onKeyUp={() => setPressed(false)}
      >
        <IconHandFinger size={19} stroke={1.8} aria-hidden="true" />
      </ActionIcon>
      <Text
        size="sm"
        fw={700}
        ta="center"
        c={bpm == null ? "dimmed" : undefined}
        className="tap-tempo-value"
        aria-live="polite"
      >
        {bpm == null ? "--" : bpm.toFixed(1)}
      </Text>
      {hasTap && (
        <>
          <ActionIcon
            className="tap-tempo-action"
            size={36}
            variant="subtle"
            color="gray"
            disabled={disabled}
            onClick={reset}
            aria-label="Reset tap tempo"
            title="Reset tap tempo"
          >
            <IconRotate size={18} stroke={1.8} aria-hidden="true" />
          </ActionIcon>
          <ActionIcon
            className="tap-tempo-action"
            size={36}
            variant="light"
            color="blue"
            disabled={disabled || bpm == null}
            onClick={() => {
              const selected = closestBpmOption(bpm, options);
              if (selected != null) {
                onApply(selected);
                reset();
              }
            }}
            aria-label="Apply tapped BPM"
            title="Apply tapped BPM"
          >
            <IconArrowRight size={19} stroke={1.8} aria-hidden="true" />
          </ActionIcon>
        </>
      )}
    </Group>
  );
}

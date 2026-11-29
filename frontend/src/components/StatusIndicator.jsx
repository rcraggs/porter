import { Text } from "@mantine/core";

const STATUS_STYLES = {
  Current: {
    emoji: "🎵",
    background: "#F8E58C",
  },
  Recorded: {
    emoji: "🎙️",
    background: "#ECEFF1",
  },
  Abandoned: {
    emoji: "⏸️",
    background: "#E1E4E7",
  },
  Finished: {
    emoji: "✓",
    background: "#F2F3F4",
  },
  Pinned: {
    emoji: "📌",
    background: "#F3B184",
  },
  Hidden: {
    emoji: "◌",
    background: "#ECEFF1",
  },
  Redundant: {
    emoji: "×",
    background: "#E1E4E7",
  },
};

export function getStatusBackground(
  status,
  showBackground = true,
) {
  if (!showBackground || !status) {
    return undefined;
  }

  return STATUS_STYLES[status]?.background;
}

export default function StatusIndicator({
  status,
  showEmoji = true,
}) {
  if (!showEmoji || !status) {
    return null;
  }

  const style = STATUS_STYLES[status];

  if (!style) {
    return null;
  }

  return (
    <Text
      component="span"
      aria-label={status}
      title={status}
      style={{
        flexShrink: 0,
        lineHeight: 1,
      }}
    >
      {style.emoji}
    </Text>
  );
}

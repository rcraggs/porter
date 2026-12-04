import { Box } from "@mantine/core";
import {
  IconCheck,
  IconEyeOff,
  IconMicrophone,
  IconMusic,
  IconPin,
  IconPlayerPause,
  IconX,
} from "@tabler/icons-react";

const STATUS_STYLES = {
  Current: {
    Icon: IconMusic,
    background: "var(--status-current-bg)",
  },
  Recorded: {
    Icon: IconMicrophone,
    background: "var(--status-recorded-bg)",
  },
  Abandoned: {
    Icon: IconPlayerPause,
    background: "var(--status-abandoned-bg)",
  },
  Finished: {
    Icon: IconCheck,
    background: "var(--status-finished-bg)",
  },
  Pinned: {
    Icon: IconPin,
    background: "var(--status-pinned-bg)",
  },
  Hidden: {
    Icon: IconEyeOff,
    background: "var(--status-hidden-bg)",
  },
  Redundant: {
    Icon: IconX,
    background: "var(--status-redundant-bg)",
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

  const { Icon } = style;

  return (
    <Box
      component="span"
      aria-label={status}
      title={status}
      style={{
        display: "inline-flex",
        alignItems: "center",
        flexShrink: 0,
        lineHeight: 1,
      }}
    >
      <Icon size={18} stroke={1.8} aria-hidden="true" />
    </Box>
  );
}

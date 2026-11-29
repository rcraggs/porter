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
    background: "#fcf4c9",
  },
  Recorded: {
    Icon: IconMicrophone,
    background: "#f5f5f3",
  },
  Abandoned: {
    Icon: IconPlayerPause,
    background: "#efefed",
  },
  Finished: {
    Icon: IconCheck,
    background: "#f8f8f6",
  },
  Pinned: {
    Icon: IconPin,
    background: "#f9dfcb",
  },
  Hidden: {
    Icon: IconEyeOff,
    background: "#f5f5f3",
  },
  Redundant: {
    Icon: IconX,
    background: "#efefed",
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

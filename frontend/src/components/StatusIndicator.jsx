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
    background: "#F8E58C",
  },
  Recorded: {
    Icon: IconMicrophone,
    background: "#ECEFF1",
  },
  Abandoned: {
    Icon: IconPlayerPause,
    background: "#E1E4E7",
  },
  Finished: {
    Icon: IconCheck,
    background: "#F2F3F4",
  },
  Pinned: {
    Icon: IconPin,
    background: "#F3B184",
  },
  Hidden: {
    Icon: IconEyeOff,
    background: "#ECEFF1",
  },
  Redundant: {
    Icon: IconX,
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

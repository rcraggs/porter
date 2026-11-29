import {
  ActionIcon,
  Badge,
  Box,
  Card,
  Group,
  Stack,
  Text,
} from "@mantine/core";
import { IconPlayerPause, IconPlayerPlay } from "@tabler/icons-react";
import StatusIndicator, { getStatusBackground } from "./StatusIndicator";

const VISIBLE_CATEGORIES = new Set([
  "Purpose",
  "Quality",
  "Sample Status",
]);

function formatDuration(seconds) {
  if (seconds == null || Number.isNaN(Number(seconds))) {
    return "—";
  }

  const totalSeconds = Math.max(0, Math.round(Number(seconds)));
  const minutes = Math.floor(totalSeconds / 60);
  const remainingSeconds = totalSeconds % 60;

  return minutes > 0
    ? `${minutes}:${String(remainingSeconds).padStart(2, "0")}`
    : `${remainingSeconds}s`;
}

export default function SampleCard({
  sample,
  onPlay,
  onOpen,
  isPlaying = false,
  showStatusEmoji = true,
  showStatusBackground = true,
}) {
  const displayTitle = sample.title?.trim() || sample.filename;

  const tags = (sample.tags ?? []).filter((tag) =>
    VISIBLE_CATEGORIES.has(tag.category)
  );

  const sampleStatus = (sample.tags ?? []).find(
    (tag) => tag.category === "Sample Status"
  )?.name ?? null;

  function handlePlay(event) {
    event.stopPropagation();
    onPlay(sample);
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onOpen(sample);
    }
  }

  return (
    <Card
      className="sample-card"
      component="article"
      withBorder
      radius="md"
      padding="sm"
      shadow="xs"
      role="button"
      tabIndex={0}
      aria-label={`Edit ${displayTitle}`}
      onClick={() => onOpen(sample)}
      onKeyDown={handleKeyDown}
      style={{
        cursor: "pointer",
        backgroundColor: getStatusBackground(
          sampleStatus,
          showStatusBackground
        ),
      }}
    >
      <Group wrap="nowrap" gap="sm" align="center">
        <ActionIcon
          type="button"
          size={36}
          radius="xl"
          variant="light"
          color="blue"
          onClick={handlePlay}
          onPointerDown={(event) => event.stopPropagation()}
          aria-label={`${isPlaying ? "Pause" : "Play"} ${displayTitle}`}
          title={isPlaying ? "Pause sample" : "Play sample"}
        >
          {isPlaying ? (
            <IconPlayerPause size={18} stroke={2} aria-hidden="true" />
          ) : (
            <IconPlayerPlay size={18} stroke={2} aria-hidden="true" />
          )}
        </ActionIcon>

        <Box style={{ flex: 1, minWidth: 0 }}>
          <Stack gap={5}>
            <Group gap="xs" wrap="nowrap" style={{ minWidth: 0 }}>
              <StatusIndicator
                status={sampleStatus}
                showEmoji={showStatusEmoji}
              />

              <Text
                fw={650}
                size="sm"
                truncate="end"
                title={displayTitle}
                style={{ flex: 1, minWidth: 0 }}
              >
                {displayTitle}
              </Text>
            </Group>

            <Group gap="xs">
              <Text size="xs" c="dimmed">
                {sample.bpm != null
                  ? `${Math.round(sample.bpm)} BPM`
                  : "— BPM"}
              </Text>

              <Text size="xs" c="dimmed" aria-hidden="true">
                •
              </Text>

              <Text size="xs" c="dimmed">
                {sample.time_signature ?? "—"}
              </Text>

              <Text size="xs" c="dimmed" aria-hidden="true">
                •
              </Text>

              <Text size="xs" c="dimmed">
                {formatDuration(sample.duration_seconds)}
              </Text>
            </Group>

            {tags.length > 0 && (
              <Group gap={5}>
                {tags.map((tag) => (
                  <Badge
                    key={tag.id}
                    size="xs"
                    radius="xl"
                    variant="light"
                    color={
                      tag.category === "Sample Status"
                        ? "orange"
                        : tag.category === "Quality"
                          ? "green"
                          : "gray"
                    }
                    tt="none"
                  >
                    {tag.name}
                  </Badge>
                ))}
              </Group>
            )}
          </Stack>
        </Box>
      </Group>
    </Card>
  );
}

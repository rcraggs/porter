import {
  ActionIcon,
  Badge,
  Box,
  Card,
  Group,
  Stack,
  Text,
} from "@mantine/core";

export default function SampleCard({
  sample,
  onPlay,
  onOpen,
  isPlaying = false,
}) {
  const VISIBLE_CATEGORIES = new Set([
    "Purpose",
    "Quality",
    "Status",
  ]);

  const tags = (sample.tags ?? []).filter(
    (tag) => VISIBLE_CATEGORIES.has(tag.category)
  );

  function handlePlay(event) {
    event.stopPropagation();
    onPlay(sample);
  }

  function handleOpen() {
    onOpen(sample);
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
      aria-label={`Edit ${sample.filename}`}
      onClick={handleOpen}
      onKeyDown={handleKeyDown}
      style={{ cursor: "pointer" }}
    >
      <Group wrap="nowrap" gap="sm" align="center">
        <ActionIcon
          type="button"
          size={44}
          radius="xl"
          variant={isPlaying ? "light" : "filled"}
          color="blue"
          onClick={handlePlay}
          onPointerDown={(event) => event.stopPropagation()}
          aria-label={`${isPlaying ? "Pause" : "Play"} ${sample.filename}`}
          title={isPlaying ? "Pause sample" : "Play sample"}
        >
          <Text
            component="span"
            fw={700}
            size={isPlaying ? "sm" : "md"}
            aria-hidden="true"
          >
            {isPlaying ? "❚❚" : "▶"}
          </Text>
        </ActionIcon>

        <Box style={{ flex: 1, minWidth: 0 }}>
          <Stack gap={5}>
            <Group
              justify="space-between"
              align="flex-start"
              wrap="nowrap"
              gap="xs"
            >
              <Text
                fw={650}
                size="sm"
                truncate
                title={sample.filename}
                style={{ flex: 1, minWidth: 0 }}
              >
                {sample.filename}
              </Text>

              <Badge
                size="sm"
                variant="light"
                color={sample.song ? "blue" : "gray"}
                style={{ flexShrink: 0 }}
              >
                {sample.song?.title ?? "Unassigned"}
              </Badge>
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
                      tag.category === "Status"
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
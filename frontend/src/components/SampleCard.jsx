import {
  ActionIcon,
  Box,
  Card,
  Divider,
  Group,
  Popover,
  Stack,
  Text,
} from "@mantine/core";
import {
  IconInfoCircle,
  IconMusicQuestion,
  IconPlus,
  IconPlayerPause,
  IconPlayerPlay,
  IconX,
} from "@tabler/icons-react";
import StatusIndicator, { getStatusBackground } from "./StatusIndicator";
import TagSummary from "./TagSummary";
import { beatConfidenceColor } from "../utils/confidenceColor";
import { isSampleReviewed } from "../utils/sampleReview";
import {
  displaySampleTitle,
  splitSampleTitle,
} from "../utils/songShorthand";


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
  recommendation = null,
  onAddToSong = null,
  onRejectMatch = null,
  addingToSong = false,
  audioAvailable = true,
  prependSongShorthand = false,
}) {
  const displayTitle = displaySampleTitle(
    sample,
    prependSongShorthand,
  );
  const titleParts = splitSampleTitle(
    sample,
    prependSongShorthand,
  );

  
  const sampleStatus = (sample.tags ?? []).find(
    (tag) => tag.category === "Sample Status"
  )?.name ?? null;

  const previewStart = Number(
    sample.preview_start_seconds ?? 0
  );
  const previewEnd = Number(
    sample.preview_end_seconds
      ?? sample.duration_seconds
  );
  const previewDuration = (
    Number.isFinite(previewStart)
    && Number.isFinite(previewEnd)
    && previewEnd >= previewStart
  )
    ? previewEnd - previewStart
    : sample.duration_seconds;

  function handlePlay(event) {
    event.stopPropagation();
    if (audioAvailable) onPlay(sample);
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
      radius="lg"
      padding="xs"
      shadow="sm"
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
      <Group wrap="nowrap" gap="xs" align="center">
        <Group gap={5} wrap="nowrap">
          {onAddToSong && (
            <ActionIcon
              type="button"
              size={32}
              radius="xl"
              variant="subtle"
              color="gray"
              loading={addingToSong}
              disabled={addingToSong}
              onClick={(event) => {
                event.stopPropagation();
                onAddToSong(sample);
              }}
              onPointerDown={(event) => event.stopPropagation()}
              aria-label={`Add ${displayTitle} to song`}
              title="Add to song"
            >
              <IconPlus size={18} stroke={2} aria-hidden="true" />
            </ActionIcon>
          )}

          {onRejectMatch && (
            <ActionIcon type="button" size={32} radius="xl" variant="subtle" color="red"
              onClick={(event) => { event.stopPropagation(); onRejectMatch(sample); }}
              onPointerDown={(event) => event.stopPropagation()}
              aria-label={`Reject ${displayTitle} as a possible match`} title="Not this song">
              <IconX size={18} stroke={2} aria-hidden="true" />
            </ActionIcon>
          )}

          <ActionIcon
            type="button"
            size={36}
            radius="xl"
            variant="light"
            color="blue"
            onClick={handlePlay}
            onPointerDown={(event) => event.stopPropagation()}
            disabled={!audioAvailable}
            aria-label={
              audioAvailable
                ? `${isPlaying ? "Pause" : "Play"} ${displayTitle}`
                : `${displayTitle} is unavailable offline`
            }
            title={
              audioAvailable
                ? isPlaying ? "Pause sample" : "Play sample"
                : "Audio unavailable offline"
            }
          >
            {isPlaying ? (
              <IconPlayerPause size={18} stroke={2} aria-hidden="true" />
            ) : (
              <IconPlayerPlay size={18} stroke={2} aria-hidden="true" />
            )}
          </ActionIcon>
        </Group>

        <Box style={{ flex: 1, minWidth: 0 }}>
          <Stack gap={3}>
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
                {titleParts.shorthand ? (
                  <>
                    <Box component="span" style={{ color: "var(--app-accent-strong)", fontWeight: 700 }}>
                      {titleParts.shorthand}:{" "}
                    </Box>
                    {titleParts.title}
                  </>
                ) : displayTitle}
              </Text>

              {!isSampleReviewed(sample) && (
                <IconMusicQuestion
                  size={18}
                  stroke={1.8}
                  color="var(--mantine-color-yellow-7)"
                  role="img"
                  aria-label="Not reviewed"
                  title="Not reviewed"
                />
              )}

              {recommendation && (
                <Popover
                  width={300}
                  position="bottom-end"
                  withArrow
                  shadow="md"
                >
                  <Popover.Target>
                    <ActionIcon
                      variant="subtle"
                      color="gray"
                      size="sm"
                      radius="xl"
                      aria-label={`Why ${displayTitle} was recommended`}
                      title="Why this sample?"
                      onClick={(event) => event.stopPropagation()}
                      onPointerDown={(event) => event.stopPropagation()}
                    >
                      <IconInfoCircle size={17} stroke={1.8} />
                    </ActionIcon>
                  </Popover.Target>

                  <Popover.Dropdown
                    onClick={(event) => event.stopPropagation()}
                  >
                    <Stack gap="xs">
                      <Text fw={600}>Why this sample?</Text>

                      {(recommendation.reasons ?? []).map((reason) => (
                        <Group
                          key={reason.label}
                          justify="space-between"
                          align="flex-start"
                          wrap="nowrap"
                        >
                          <Stack gap={0} style={{ minWidth: 0 }}>
                            <Text size="sm" fw={500}>
                              {reason.label}
                            </Text>
                            <Text size="xs" c="dimmed">
                              {reason.detail}
                            </Text>
                          </Stack>

                          <Text size="sm" fw={600}>
                            +{reason.points}
                          </Text>
                        </Group>
                      ))}

                      <Divider />

                      <Group justify="space-between">
                        <Text fw={600}>Total</Text>
                        <Text fw={700}>{recommendation.score}</Text>
                      </Group>
                    </Stack>
                  </Popover.Dropdown>
                </Popover>
              )}
            </Group>

            <Group gap="xs">
              <Text
                size="xs"
                c={sample.bpm != null
                  ? beatConfidenceColor(sample.beat_confidence) ?? "dimmed"
                  : "dimmed"}
                title={sample.beat_confidence != null
                  ? `BPM confidence ${Math.round(Number(sample.beat_confidence) * 100)}%`
                  : undefined}
              >
                {sample.bpm != null
                  ? `${Math.round(sample.bpm)} BPM`
                  : "— BPM"}
              </Text>

              <Text size="xs" c="dimmed" aria-hidden="true">
                •
              </Text>

              <Text
                size="xs"
                c="dimmed"
              >
                {sample.time_signature ?? "—"}
              </Text>

              <Text size="xs" c="dimmed" aria-hidden="true">
                •
              </Text>

              <Text size="xs" c="dimmed">
                {formatDuration(previewDuration)}
              </Text>
            </Group>
            <TagSummary
              tags={sample.tags}
            />
            {sample.notes?.trim() && (
              <Text size="xs" c="dimmed" mt={6}>
                {sample.notes}
              </Text>
            )}
          </Stack>
        </Box>
      </Group>


    </Card>
  );
}

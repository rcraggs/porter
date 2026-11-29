import { Stack, Text } from "@mantine/core";
import SampleCard from "./SampleCard";

export default function SampleList({
  samples = [],
  onPlay,
  onOpen,
  playingSampleId = null,
  isPlaying = false,
  showStatusEmoji = true,
  showStatusBackground = true,
  showRecommendationInfo = false,
  onAddToSong = null,
  addingSampleIds = null,
  renderSample = null,
  emptyMessage = "No samples to show.",
}) {
  if (samples.length === 0) {
    return (
      <Text size="sm" c="dimmed">
        {emptyMessage}
      </Text>
    );
  }

  return (
    <Stack gap="xs">
      {samples.map((sample) => {
        const card = (
          <SampleCard
            key={sample.id}
            sample={sample}
            onPlay={onPlay}
            onOpen={onOpen}
            isPlaying={playingSampleId === sample.id && isPlaying}
            showStatusEmoji={showStatusEmoji}
            showStatusBackground={showStatusBackground}
            recommendation={
              showRecommendationInfo
                ? {
                    score: sample.score,
                    reasons: sample.score_reasons ?? [],
                  }
                : null
            }
            onAddToSong={onAddToSong}
            addingToSong={addingSampleIds?.has(sample.id) ?? false}
          />
        );

        if (renderSample) {
          return renderSample(sample, card);
        }

        return card;
      })}
    </Stack>
  );
}

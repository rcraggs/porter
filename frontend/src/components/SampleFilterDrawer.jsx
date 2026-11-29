import {
  Button,
  Drawer,
  Group,
  Stack,
  Switch,
  Text,
} from "@mantine/core";
import { useMemo } from "react";
import { useSampleFilters } from "../context/SampleFilterContext";
import TagFilterSection from "./TagFilterSection";

function FilterContents({
  categories,
  samples,
  showSongSampleToggle,
  onDone,
  showDoneButton,
}) {
  const {
    filters,
    setCategoryFilter,
    clearFilters,
    activeFilterCount,
    filterSamples,
    filterSongSamples,
    setFilterSongSamples,
  } = useSampleFilters();

  const sampleCategories = useMemo(
    () => categories.filter((category) => category.applies_to_samples),
    [categories]
  );

  const matchingCount = useMemo(
    () => filterSamples(samples).length,
    [filterSamples, samples]
  );

  return (
    <Stack gap="lg">
      <Group justify="space-between" align="center">
        <Text size="sm" c="dimmed">
          {matchingCount} samples match
        </Text>
        <Button
          variant="subtle"
          size="compact-sm"
          disabled={activeFilterCount === 0 && !filterSongSamples}
          onClick={clearFilters}
        >
          Clear filters
        </Button>
      </Group>

      {showSongSampleToggle && (
        <Switch
          label="Filter samples already in this song"
          description="Off by default so the song's existing samples remain visible."
          checked={filterSongSamples}
          onChange={(event) =>
            setFilterSongSamples(event.currentTarget.checked)
          }
        />
      )}

      <Stack gap="sm">
        {sampleCategories.map((category) => (
          <TagFilterSection
            key={category.id}
            category={category}
            selectedValues={filters[String(category.id)] ?? []}
            onChange={(values) =>
              setCategoryFilter(category.id, values)
            }
          />
        ))}
      </Stack>

      {showDoneButton && (
        <Button fullWidth onClick={onDone}>
          Show {matchingCount} samples
        </Button>
      )}
    </Stack>
  );
}

export default function SampleFilterDrawer({
  opened,
  onClose,
  categories = [],
  samples = [],
  showSongSampleToggle = false,
  embedded = false,
}) {
  if (embedded) {
    return (
      <FilterContents
        categories={categories}
        samples={samples}
        showSongSampleToggle={showSongSampleToggle}
        onDone={onClose}
        showDoneButton={false}
      />
    );
  }

  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="right"
      size="sm"
      title="Filter samples"
    >
      <FilterContents
        categories={categories}
        samples={samples}
        showSongSampleToggle={showSongSampleToggle}
        onDone={onClose}
        showDoneButton
      />
    </Drawer>
  );
}

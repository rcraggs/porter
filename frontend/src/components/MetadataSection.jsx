import {
  Accordion,
  Badge,
  Chip,
  Group,
  Loader,
  Stack,
  Text,
} from "@mantine/core";

export default function MetadataSection({
  category,
  selectedTagIds = [],
  onChange,
  saving = false,
}) {
  const isMultiple =
    category.selection_mode === "multiple";

  function handleChange(value) {
    if (isMultiple) {
      onChange(
        value.map((tagId) => Number(tagId))
      );
      return;
    }

    // For single-select categories, selecting a different
    // tag replaces the previous selection.
    if (value === null || value === undefined || value === "") {
      onChange([]);
      return;
    }

    const tagId = Number(value);

    // Clicking the currently selected tag again clears it.
    if (
      selectedTagIds.length === 1 &&
      selectedTagIds[0] === tagId
    ) {
      onChange([]);
      return;
    }

    onChange([tagId]);
  }

  const value = isMultiple
    ? selectedTagIds.map(String)
    : selectedTagIds.length > 0
      ? String(selectedTagIds[0])
      : null;

  return (
    <Accordion
      variant="contained"
      radius="md"
    >
      <Accordion.Item
        value={`category-${category.id}`}
      >
        <Accordion.Control>
          <Group
            justify="space-between"
            wrap="nowrap"
          >
            <Text fw={600}>
              {category.name}
            </Text>

            {selectedTagIds.length > 0 && (
              <Badge
                variant="light"
                color="blue"
                size="sm"
              >
                {selectedTagIds.length}
              </Badge>
            )}
          </Group>
        </Accordion.Control>

        <Accordion.Panel>
          <Stack gap="sm">
            {saving && (
              <Group gap="xs">
                <Loader size="xs" />

                <Text size="xs" c="dimmed">
                  Saving
                </Text>
              </Group>
            )}

            <Chip.Group
              multiple={isMultiple}
              value={value}
              onChange={handleChange}
            >
              <Group gap="sm">
                {category.tags.map((tag) => (
                  <Chip
                    key={tag.id}
                    value={String(tag.id)}
                    size="md"
                    radius="xl"
                    disabled={saving}
                  >
                    {tag.name}
                  </Chip>
                ))}
              </Group>
            </Chip.Group>

            {category.tags.length === 0 && (
              <Text
                size="sm"
                c="dimmed"
              >
                No options available.
              </Text>
            )}
          </Stack>
        </Accordion.Panel>
      </Accordion.Item>
    </Accordion>
  );
}
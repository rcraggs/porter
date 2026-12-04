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
  const isMultiple = category.selection_mode === "multiple";

  function handleSingleChange(tagId, checked) {
    if (checked) {
      onChange([tagId]);
    } else {
      onChange([]);
    }
  }

  return (
    <Accordion variant="contained" radius="lg">
      <Accordion.Item value={`category-${category.id}`}>
        <Accordion.Control>
          <Group justify="space-between" wrap="nowrap">
            <Text fw={600}>{category.name}</Text>

            {selectedTagIds.length > 0 && (
              <Badge variant="light" color="blue" size="sm">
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

            {isMultiple ? (
              <Chip.Group
                multiple
                value={selectedTagIds.map(String)}
                onChange={(values) =>
                  onChange(values.map((tagId) => Number(tagId)))
                }
              >
                <Group gap="sm">
                  {category.tags.map((tag) => (
                    <Chip
                      key={tag.id}
                      value={String(tag.id)}
                      size="md"
                      radius="md"
                      disabled={saving}
                    >
                      {tag.name}
                    </Chip>
                  ))}
                </Group>
              </Chip.Group>
            ) : (
              <Group gap="sm">
                {category.tags.map((tag) => {
                  const checked = selectedTagIds.includes(tag.id);

                  return (
                    <Chip
                      key={tag.id}
                      checked={checked}
                      onChange={(nextChecked) =>
                        handleSingleChange(
                          tag.id,
                          nextChecked
                        )
                      }
                      size="md"
                      radius="md"
                      disabled={saving}
                    >
                      {tag.name}
                    </Chip>
                  );
                })}
              </Group>
            )}

            {category.tags.length === 0 && (
              <Text size="sm" c="dimmed">
                No options available.
              </Text>
            )}
          </Stack>
        </Accordion.Panel>
      </Accordion.Item>
    </Accordion>
  );
}

import {
  Accordion,
  Badge,
  Chip,
  Group,
  Stack,
  Text,
} from "@mantine/core";
import { NO_TAG } from "../context/SampleFilterContext";

export default function TagFilterSection({
  category,
  selectedValues = [],
  onChange,
}) {
  return (
    <Accordion variant="contained" radius="md">
      <Accordion.Item value={`filter-category-${category.id}`}>
        <Accordion.Control>
          <Group justify="space-between" wrap="nowrap">
            <Text fw={600}>{category.name}</Text>

            {selectedValues.length > 0 && (
              <Badge size="sm" variant="light">
                {selectedValues.length}
              </Badge>
            )}
          </Group>
        </Accordion.Control>

        <Accordion.Panel>
          <Stack gap="sm">
            <Text size="xs" c="dimmed">
              Matches any selected option in this category.
            </Text>

            <Chip.Group
              multiple
              value={selectedValues}
              onChange={onChange}
            >
              <Group gap="sm">
                <Chip value={NO_TAG} radius="xl">
                  No tag
                </Chip>

                {category.tags.map((tag) => (
                  <Chip
                    key={tag.id}
                    value={String(tag.id)}
                    radius="xl"
                  >
                    {tag.name}
                  </Chip>
                ))}
              </Group>
            </Chip.Group>
          </Stack>
        </Accordion.Panel>
      </Accordion.Item>
    </Accordion>
  );
}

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
  label,
  values = [],
  options = [],
  onChange,
  saving = false,
}) {
  return (
    <Accordion
      variant="contained"
      radius="md"
    >
      <Accordion.Item value="metadata">
        <Accordion.Control>
          <Group justify="space-between" wrap="nowrap">
            <Text fw={600}>
              {label}
            </Text>

            {values.length > 0 && (
              <Badge
                variant="light"
                color="blue"
                size="sm"
              >
                {values.length}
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
              multiple
              value={values}
              onChange={onChange}
            >
              <Group gap="sm">
                {options.map((option) => (
                  <Chip
                    key={option}
                    value={option}
                    size="md"
                    radius="xl"
                    disabled={saving}
                  >
                    {option}
                  </Chip>
                ))}
              </Group>
            </Chip.Group>

            {options.length === 0 && (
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
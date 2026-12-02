import { Badge, Group } from "@mantine/core";

export default function TagSummary({
  tags = [],
  excludeCategories = [],
}) {
  const excluded = new Set(excludeCategories);

  const visibleTags = tags.filter(
    (tag) => !excluded.has(tag.category),
  );

  if (!visibleTags.length) return null;

  return (
    <Group gap={5} mt={4}>
      {visibleTags.map((tag) => (
        <Badge
          key={tag.id}
          color={tag.color ?? "gray"}
          variant="light"
          size="sm"
          radius="xl"
        >
          {tag.name}
        </Badge>
      ))}
    </Group>
  );
}
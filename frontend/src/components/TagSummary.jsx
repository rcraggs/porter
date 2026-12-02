import { Badge, Group } from "@mantine/core";

export default function TagSummary({ tags = [] }) {
  if (!tags.length) return null;

  return (
    <Group gap={5} mt={4}>
      {tags.map((tag) => (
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
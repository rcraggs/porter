import { Box, Text } from "@mantine/core";
import { IconCheck } from "@tabler/icons-react";

const CATEGORY_COLORS = [
  "blue",
  "grape",
  "teal",
  "orange",
  "cyan",
  "pink",
  "lime",
  "violet",
];

export default function TagWall({
  sample,
  categories,
  saving,
  onTagsChange,
}) {
  if (!sample) return null;

  const selectedIds = new Set((sample.tags ?? []).map((tag) => tag.id));

  function categorySelectedIds(category) {
    const tagIds = new Set(category.tags.map((tag) => tag.id));
    return (sample.tags ?? [])
      .filter((tag) => tagIds.has(tag.id))
      .map((tag) => tag.id);
  }

  function toggleTag(category, tag) {
    if (saving) return;

    const current = categorySelectedIds(category);
    const selected = current.includes(tag.id);

    const next =
      category.selection_mode === "multiple"
        ? selected
          ? current.filter((id) => id !== tag.id)
          : [...current, tag.id]
        : selected
          ? []
          : [tag.id];

    onTagsChange(sample.id, category.id, next);
  }

  return (
    <Box
      mt="xs"
      p="sm"
      style={{
        display: "flex",
        flexWrap: "wrap",
        alignItems: "center",
        gap: 8,
        border: "1px solid var(--mantine-color-gray-3)",
        borderRadius: "var(--mantine-radius-sm)",
      }}
    >
      {categories.flatMap((category, categoryIndex) => {
        const color = CATEGORY_COLORS[categoryIndex % CATEGORY_COLORS.length];
        const items = [];

        if (categoryIndex > 0) {
          items.push(
            <Box
              key={`separator-${category.id}`}
              aria-hidden="true"
              style={{
                width: 1,
                height: 28,
                background: "var(--mantine-color-gray-4)",
                marginInline: 2,
              }}
            />,
          );
        }

        items.push(
          <Text
            key={`label-${category.id}`}
            size="sm"
            fw={600}
            c="dimmed"
            style={{ whiteSpace: "nowrap" }}
          >
            {category.name}
          </Text>,
        );

        category.tags.forEach((tag) => {
          const selected = selectedIds.has(tag.id);
          items.push(
            <Box
              key={tag.id}
              component="button"
              type="button"
              disabled={saving}
              aria-pressed={selected}
              title={`${category.name}: ${tag.name}`}
              onClick={() => toggleTag(category, tag)}
              style={{
                height: 32,
                paddingInline: 11,
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                gap: 5,
                borderRadius: 16,
                border: `1px solid var(--mantine-color-${color}-${selected ? 7 : 4})`,
                background: `var(--mantine-color-${color}-${selected ? 7 : 0})`,
                color: selected
                  ? "var(--mantine-color-white)"
                  : `var(--mantine-color-${color}-9)`,
                font: "inherit",
                fontSize: "var(--mantine-font-size-sm)",
                fontWeight: selected ? 600 : 500,
                lineHeight: 1,
                whiteSpace: "nowrap",
                cursor: saving ? "default" : "pointer",
              }}
            >
              {selected && <IconCheck size={14} stroke={2.5} />}
              <span>{tag.name}</span>
            </Box>,
          );
        });

        return items;
      })}
    </Box>
  );
}

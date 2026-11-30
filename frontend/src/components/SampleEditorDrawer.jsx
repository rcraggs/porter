import {
  ActionIcon,
  Drawer,
  Group,
  Select,
  Stack,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useEffect, useState } from "react";
import MetadataSection from "./MetadataSection";
import SamplePreviewEditor from "./SamplePreviewEditor";
import SongPicker from "./SongPicker";

const TIME_SIGNATURE_OPTIONS = ["4/4", "3/4", "6/8", "2/4", "Unknown"];

const SAMPLE_BPM_OPTIONS = [
  60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160,
].map((value) => ({
  value: String(value),
  label: `${value} BPM`,
}));

export default function SampleEditorDrawer({
  sample,
  opened,
  saving,
  categories,
  songs,
  onClose,
  onUpdate,
  onTagsChange,
  onAssignSong,
  onRemoveSong,
  onCreateSong,
}) {
  const [editingTitle, setEditingTitle] = useState(false);
  const [title, setTitle] = useState("");

  useEffect(() => {
    setEditingTitle(false);
    setTitle(sample?.title?.trim() || sample?.filename || "");
  }, [sample]);

  if (!sample) return null;

  const displayTitle = sample.title?.trim() || sample.filename;

  function selectedTagIds(category) {
    const ids = new Set(category.tags.map((tag) => tag.id));
    return (sample.tags ?? [])
      .filter((tag) => ids.has(tag.id))
      .map((tag) => tag.id);
  }

  async function saveTitle() {
    const trimmed = title.trim();
    const nextTitle = trimmed && trimmed !== sample.filename ? trimmed : null;

    if (nextTitle !== (sample.title ?? null)) {
      try {
        await onUpdate(sample.id, { title: nextTitle });
      } catch {
        setTitle(displayTitle);
      }
    }

    setEditingTitle(false);
  }

  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="bottom"
      size="75%"
      radius="lg"
      title={
        <Group gap="md" wrap="nowrap" style={{ width: "100%", minWidth: 0 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            {editingTitle ? (
              <TextInput
                aria-label="Sample title"
                value={title}
                autoFocus
                disabled={saving}
                onChange={(event) => setTitle(event.target.value)}
                onBlur={saveTitle}
                onKeyDown={(event) => {
                  if (event.key === "Enter") event.currentTarget.blur();
                  if (event.key === "Escape") {
                    setTitle(displayTitle);
                    setEditingTitle(false);
                  }
                }}
              />
            ) : (
              <Group gap="xs" wrap="nowrap" style={{ minWidth: 0 }}>
                <Title
                  order={2}
                  size="h4"
                  style={{
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {displayTitle}
                </Title>
                <ActionIcon
                  variant="subtle"
                  aria-label="Edit sample title"
                  title="Edit sample title"
                  onClick={() => setEditingTitle(true)}
                >
                  ✎
                </ActionIcon>
              </Group>
            )}
          </div>

          {sample.title && (
            <Text
              size="xs"
              c="dimmed"
              truncate="end"
              title={sample.filename}
              style={{
                maxWidth: "60%",
                flexShrink: 1,
                whiteSpace: "nowrap",
              }}
            >
              File: {sample.filename}
            </Text>
          )}
        </Group>
      }
    >
      <Stack gap="lg">
        <SamplePreviewEditor
          sample={sample}
          saving={saving}
          onUpdate={onUpdate}
        />

        <Group grow wrap="nowrap" align="flex-start">
          <Select
            label="BPM"
            placeholder="No BPM"
            data={SAMPLE_BPM_OPTIONS}
            value={
              sample.bpm != null
                ? String(Math.round(sample.bpm / 10) * 10)
                : null
            }
            disabled={saving}
            clearable
            allowDeselect
            onChange={(value) =>
              onUpdate(sample.id, {
                bpm: value ? Number(value) : null,
              })
            }
          />

          <Select
            label="Time signature"
            data={TIME_SIGNATURE_OPTIONS}
            value={sample.time_signature ?? "Unknown"}
            disabled={saving}
            allowDeselect={false}
            onChange={(value) =>
              onUpdate(sample.id, {
                time_signature: value ?? "Unknown",
              })
            }
          />
        </Group>

        <SongPicker
          sample={sample}
          songs={songs}
          busy={saving}
          onAssign={onAssignSong}
          onRemove={onRemoveSong}
          onCreate={onCreateSong}
        />

        <Stack gap="sm">
          {categories.map((category) => (
            <MetadataSection
              key={category.id}
              category={category}
              selectedTagIds={selectedTagIds(category)}
              saving={saving}
              onChange={(tagIds) =>
                onTagsChange(sample.id, category.id, tagIds)
              }
            />
          ))}
        </Stack>
      </Stack>
    </Drawer>
  );
}

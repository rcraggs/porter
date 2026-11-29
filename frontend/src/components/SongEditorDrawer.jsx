import {
  ActionIcon,
  Button,
  Drawer,
  Group,
  NumberInput,
  Stack,
  Text,
  Textarea,
  TextInput,
  Title,
} from "@mantine/core";
import { IconPencil } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import MetadataSection from "./MetadataSection";

export default function SongEditorDrawer({
  song,
  opened,
  categories,
  saving,
  onClose,
  onUpdate,
  onTagsChange,
}) {
  const [editingTitle, setEditingTitle] = useState(false);
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [bpm, setBpm] = useState("");

  useEffect(() => {
    setEditingTitle(false);
    setTitle(song?.title ?? "");
    setNotes(song?.notes ?? "");
    setBpm(song?.bpm ?? "");
  }, [song]);

  if (!song) return null;

  function selectedTagIds(category) {
    const ids = new Set(category.tags.map((tag) => tag.id));
    return (song.tags ?? []).filter((tag) => ids.has(tag.id)).map((tag) => tag.id);
  }

  async function saveTitle() {
    const value = title.trim();
    if (!value) setTitle(song.title);
    else if (value !== song.title) await onUpdate(song.id, { title: value });
    setEditingTitle(false);
  }

  async function saveNotes() {
    const value = notes.trim();
    if (value !== (song.notes ?? "")) await onUpdate(song.id, { notes: value || null });
  }

  async function saveBpm() {
    const value = bpm === "" || bpm === null ? null : Number(bpm);
    if (value !== song.bpm) await onUpdate(song.id, { bpm: value });
  }

  const created = song.created_at
    ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(song.created_at))
    : "Unknown";

  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="bottom"
      size="90%"
      radius="lg"
      title={
        editingTitle ? (
          <TextInput
            aria-label="Song title"
            value={title}
            autoFocus
            onChange={(event) => setTitle(event.target.value)}
            onBlur={saveTitle}
            onKeyDown={(event) => {
              if (event.key === "Enter") event.currentTarget.blur();
              if (event.key === "Escape") {
                setTitle(song.title);
                setEditingTitle(false);
              }
            }}
          />
        ) : (
          <Group gap="xs" wrap="nowrap">
            <Title
              order={2}
              size="h4"
              style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            >
              {song.title}
            </Title>
            <ActionIcon variant="subtle" aria-label="Edit song title" onClick={() => setEditingTitle(true)}>
              ✎
            </ActionIcon>
          </Group>
        )
      }
      overlayProps={{ backgroundOpacity: 0.45, blur: 2 }}
    >
      <Stack gap="lg">
        <Text size="sm" c="dimmed">Created {created}</Text>
        <NumberInput
          label="BPM"
          value={bpm}
          min={1}
          decimalScale={1}
          disabled={saving}
          onChange={setBpm}
          onBlur={saveBpm}
        />
        <Textarea
          label="Notes"
          value={notes}
          minRows={4}
          disabled={saving}
          onChange={(event) => setNotes(event.target.value)}
          onBlur={saveNotes}
        />
        <Stack gap="sm">
          {categories.map((category) => (
            <MetadataSection
              key={category.id}
              category={category}
              selectedTagIds={selectedTagIds(category)}
              saving={saving}
              onChange={(tagIds) => onTagsChange(song.id, category.id, tagIds)}
            />
          ))}
        </Stack>
        <Button variant="default" onClick={onClose}>Close</Button>
      </Stack>
    </Drawer>
  );
}

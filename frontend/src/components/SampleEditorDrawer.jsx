import {
  ActionIcon,
  Box,
  Button,
  Drawer,
  Grid,
  Group,
  Modal,
  MultiSelect,
  Select,
  Stack,
  Text,
  Textarea,
  TextInput,
  Title,
} from "@mantine/core";
import {
  IconCopy,
  IconPencil,
  IconTrash,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import SamplePreviewEditor from "./SamplePreviewEditor";
import SongPicker from "./SongPicker";

const TIME_SIGNATURE_OPTIONS = ["4/4", "3/4", "6/8", "2/4", "Unknown"];
const SAMPLE_BPM_OPTIONS = [
  60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160,
].map((value) => ({ value: String(value), label: `${value} BPM` }));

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
  onDuplicate,
  onDelete,
  onPreviewPlaybackStart,
  stopPreviewPlaybackToken = 0,
}) {
  const [editingTitle, setEditingTitle] = useState(false);
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [deleteConfirmationOpen, setDeleteConfirmationOpen] = useState(false);

  useEffect(() => {
    setEditingTitle(false);
    setTitle(sample?.title?.trim() || sample?.filename || "");
    setNotes(sample?.notes ?? "");
  }, [sample]);

  if (!sample) return null;

  const displayTitle = sample.title?.trim() || sample.filename;

  function selectedTagIds(category) {
    const ids = new Set(category.tags.map((tag) => tag.id));
    return (sample.tags ?? [])
      .filter((tag) => ids.has(tag.id))
      .map((tag) => String(tag.id));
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

  async function saveNotes() {
    const nextNotes = notes.trim() || null;

    if (nextNotes !== (sample.notes ?? null)) {
      try {
        await onUpdate(sample.id, { notes: nextNotes });
      } catch {
        setNotes(sample.notes ?? "");
      }
    }
  }

  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="bottom"
      size="85dvh"
      radius={0}
      withCloseButton
      closeButtonProps={{ "aria-label": "Close sample editor", title: "Close" }}
      styles={{
        content: { borderRadius: 0, overflow: "hidden" },
        body: { height: "calc(85dvh - 60px)", padding: 0, overflow: "hidden" },
      }}
      title={
        <Group gap="md" wrap="nowrap" style={{ width: "100%", minWidth: 0 }}>
          <Box style={{ flex: 1, minWidth: 0 }}>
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
              <Group gap="xs" wrap="nowrap">
                <Title order={2} size="h4" truncate="end">{displayTitle}</Title>
                <ActionIcon
                  variant="subtle"
                  aria-label="Edit sample title"
                  title="Edit sample title"
                  onClick={() => setEditingTitle(true)}
                >
                  <IconPencil size={18} />
                </ActionIcon>
              </Group>
            )}
          </Box>
          <Text
            size="xs"
            c="dimmed"
            truncate="end"
            title={sample.filename}
            style={{ maxWidth: "40%", whiteSpace: "nowrap" }}
          >
            {sample.filename}
          </Text>
        </Group>
      }
    >
      <Stack gap={0} style={{ height: "100%" }}>
        <Box
          style={{
            flex: 1,
            minHeight: 0,
            overflowY: "auto",
            padding: "var(--mantine-spacing-sm)",
          }}
        >
          <Stack gap="sm">
            <SamplePreviewEditor
              sample={sample}
              saving={saving}
              onUpdate={onUpdate}
              onPlaybackStart={onPreviewPlaybackStart}
              stopPlaybackToken={stopPreviewPlaybackToken}
            />

            <Grid gutter="xs">
              <Grid.Col span={{ base: 6, sm: 6 }}>
                <Select
                  label="BPM"
                  placeholder="No BPM"
                  data={SAMPLE_BPM_OPTIONS}
                  value={sample.bpm != null ? String(Math.round(sample.bpm / 10) * 10) : null}
                  disabled={saving}
                  clearable
                  onChange={(value) => onUpdate(sample.id, { bpm: value ? Number(value) : null })}
                />
              </Grid.Col>

              <Grid.Col span={{ base: 6, sm: 6 }}>
                <Select
                  label="Time signature"
                  data={TIME_SIGNATURE_OPTIONS}
                  value={sample.time_signature ?? "Unknown"}
                  disabled={saving}
                  allowDeselect={false}
                  onChange={(value) => onUpdate(sample.id, { time_signature: value ?? "Unknown" })}
                />
              </Grid.Col>
            </Grid>


            <Textarea
              label="Notes"
              placeholder="Add notes about this sample"
              value={notes}
              disabled={saving}
              autosize
              minRows={2}
              maxRows={6}
              onChange={(event) => setNotes(event.target.value)}
              onBlur={saveNotes}
            />

            <SongPicker
              sample={sample}
              songs={songs}
              busy={saving}
              onAssign={onAssignSong}
              onRemove={onRemoveSong}
              onCreate={onCreateSong}
            />

            <Grid gutter="xs">
              {categories.map((category) => {
                const data = category.tags.map((tag) => ({
                  value: String(tag.id),
                  label: tag.name,
                }));
                const values = selectedTagIds(category);
                const isMultiple = category.selection_mode === "multiple";

                return (
                  <Grid.Col key={category.id} span={{ base: 12, sm: 6, md: 4 }}>
                    {isMultiple ? (
                      <MultiSelect
                        label={category.name}
                        data={data}
                        value={values}
                        searchable
                        clearable
                        disabled={saving}
                        hidePickedOptions
                        maxDropdownHeight={220}
                        onChange={(nextValues) =>
                          onTagsChange(sample.id, category.id, nextValues.map(Number))
                        }
                      />
                    ) : (
                      <Select
                        label={category.name}
                        data={data}
                        value={values[0] ?? null}
                        searchable
                        clearable
                        disabled={saving}
                        maxDropdownHeight={220}
                        onChange={(value) =>
                          onTagsChange(
                            sample.id,
                            category.id,
                            value ? [Number(value)] : []
                          )
                        }
                      />
                    )}
                  </Grid.Col>
                );
              })}
            </Grid>
          </Stack>
        </Box>

        <Group
          grow
          p="sm"
          style={{
            flexShrink: 0,
            borderTop: "1px solid var(--mantine-color-gray-4)",
            background: "var(--mantine-color-body)",
          }}
        >
          <Button
            color="green"
            variant="light"
            leftSection={<IconCopy size={18} />}
            disabled={saving}
            onClick={() => onDuplicate(sample)}
          >
            Duplicate sample
          </Button>
          <Button
            color="red"
            variant="light"
            leftSection={<IconTrash size={18} />}
            disabled={saving}
            onClick={() => setDeleteConfirmationOpen(true)}
          >
            Delete sample
          </Button>
        </Group>
      </Stack>

      <Modal
        opened={deleteConfirmationOpen}
        onClose={() => setDeleteConfirmationOpen(false)}
        title="Delete sample?"
        centered
      >
        <Stack>
          <Text>
            Delete “{displayTitle}”? The audio file will only be removed if no
            other sample references it. Its processed hash will be retained.
          </Text>
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setDeleteConfirmationOpen(false)}>
              Cancel
            </Button>
            <Button
              color="red"
              leftSection={<IconTrash size={18} />}
              loading={saving}
              onClick={async () => {
                await onDelete(sample);
                setDeleteConfirmationOpen(false);
              }}
            >
              Delete permanently
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Drawer>
  );
}

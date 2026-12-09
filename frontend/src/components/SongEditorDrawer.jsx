import {
  ActionIcon,
  Box,
  Button,
  Drawer,
  Group,
  Modal,
  Select,
  Stack,
  Text,
  Textarea,
  TextInput,
  Title,
} from "@mantine/core";
import { IconCheck, IconTrash } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import TagWall from "./TagWall";
import TapTempo from "./TapTempo";

const SONG_STATUS_OPTIONS = ["Current", "Finished", "Recorded", "Abandoned"];
const TIME_SIGNATURE_OPTIONS = ["4/4", "3/4", "6/8", "2/4", "Unknown"];

const SONG_BPM_OPTIONS = [
  60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160,
].map((value) => ({
  value: String(value),
  label: `${value} BPM`,
}));

export default function SongEditorDrawer({
  song,
  opened,
  categories,
  saving,
  onClose,
  onUpdate,
  onTagsChange,
  onDelete,
}) {
  const [editingTitle, setEditingTitle] = useState(false);
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [shorthandName, setShorthandName] = useState("");
  const [bpm, setBpm] = useState("");
  const [timeSignature, setTimeSignature] = useState("Unknown");
  const [deleteConfirmationOpen, setDeleteConfirmationOpen] = useState(false);

  useEffect(() => {
    setEditingTitle(false);
    setTitle(song?.title ?? "");
    setNotes(song?.notes ?? "");
    setShorthandName(
      song?.shorthand_name ?? song?.short_name ?? song?.shorthand ?? "",
    );
    setBpm(song?.bpm != null ? String(Math.round(song.bpm / 10) * 10) : "");
    setTimeSignature(song?.time_signature ?? "Unknown");
    setDeleteConfirmationOpen(false);
  }, [song]);

  if (!song) return null;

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

  async function saveShorthandName() {
    const value = shorthandName.trim();
    const current = song.shorthand_name
      ?? song.short_name
      ?? song.shorthand
      ?? "";
    if (value !== current) {
      await onUpdate(song.id, { shorthand_name: value || null });
    }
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
        <Box className="song-editor-metadata-grid">
          <TextInput
            label="Shorthand"
            value={shorthandName}
            maxLength={10}
            placeholder="e.g. CHR"
            disabled={saving}
            onChange={(event) => setShorthandName(event.currentTarget.value)}
            onBlur={saveShorthandName}
          />
          <Select
            label="BPM"
            placeholder="No BPM"
            data={SONG_BPM_OPTIONS}
            value={bpm || null}
            disabled={saving}
            clearable
            allowDeselect
            onChange={(value) => {
              setBpm(value ?? "");
              const numericValue = value ? Number(value) : null;
              if (numericValue !== song.bpm) {
                onUpdate(song.id, { bpm: numericValue });
              }
            }}
          />
          <Select
            label="Time signature"
            data={TIME_SIGNATURE_OPTIONS}
            value={timeSignature}
            disabled={saving}
            allowDeselect={false}
            onChange={(value) => {
              const nextValue = value ?? "Unknown";
              setTimeSignature(nextValue);
              if (nextValue !== (song.time_signature ?? "Unknown")) {
                onUpdate(song.id, { time_signature: nextValue });
              }
            }}
          />
          <Textarea
            label="Notes"
            value={notes}
            minRows={4}
            disabled={saving}
            onChange={(event) => setNotes(event.target.value)}
            onBlur={saveNotes}
          />
        </Box>
        <Box className="song-tap-tempo-row">
          <TapTempo
            key={song.id}
            options={SONG_BPM_OPTIONS}
            disabled={saving}
            onApply={(value) => {
              setBpm(String(value));
              if (value !== song.bpm) {
                onUpdate(song.id, { bpm: value });
              }
            }}
          />
        </Box>
        <TagWall
          item={song}
          categories={categories}
          saving={saving}
          onTagsChange={onTagsChange}
        />
        <Box className="song-status-choice-row">
          <Text size="sm" fw={600} c="dimmed">
            Status
          </Text>
          <Group gap={8} wrap="wrap">
            {SONG_STATUS_OPTIONS.map((status) => {
              const selected = song.status === status;
              return (
                <Box
                  key={status}
                  component="button"
                  type="button"
                  disabled={saving}
                  aria-pressed={selected}
                  onClick={() => {
                    const nextStatus = selected ? null : status;
                    onUpdate(song.id, { status: nextStatus });
                  }}
                  className={`song-status-choice ${selected ? "is-selected" : ""}`}
                >
                  {selected && <IconCheck size={14} stroke={2.5} />}
                  <span>{status}</span>
                </Box>
              );
            })}
          </Group>
        </Box>
        {onDelete && (
          <Group justify="flex-end">
            <Button
              color="red"
              variant="light"
              leftSection={<IconTrash size={18} />}
              disabled={saving}
              onClick={() => setDeleteConfirmationOpen(true)}
            >
              Delete song
            </Button>
          </Group>
        )}
      </Stack>
      <Modal
        opened={deleteConfirmationOpen}
        onClose={() => setDeleteConfirmationOpen(false)}
        title="Delete song?"
        centered
      >
        <Stack>
          <Text>
            Delete “{song.title}”? All samples allocated to this song will be
            marked unallocated.
          </Text>
          <Group justify="flex-end">
            <Button
              variant="default"
              onClick={() => setDeleteConfirmationOpen(false)}
            >
              Cancel
            </Button>
            <Button
              color="red"
              loading={saving}
              leftSection={<IconTrash size={18} />}
              onClick={async () => {
                await onDelete(song);
                setDeleteConfirmationOpen(false);
              }}
            >
              Delete
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Drawer>
  );
}

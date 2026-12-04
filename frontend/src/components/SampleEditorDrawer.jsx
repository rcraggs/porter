import {
  ActionIcon,
  Alert,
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
import {
  IconArrowBadgeLeft,
  IconCopy,
  IconMusicQuestion,
  IconPencil,
  IconRefresh,
  IconTrash,
  IconCheck,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import SamplePreviewEditor from "./SamplePreviewEditor";
import SongPicker from "./SongPicker";
import TagWall from "./TagWall";
import TapTempo from "./TapTempo";
import { beatConfidenceColor } from "../utils/confidenceColor";
import { isSampleReviewed } from "../utils/sampleReview";

const TIME_SIGNATURE_OPTIONS = [
  "4/4",
  "3/4",
  "6/8",
  "2/4",
  {
    value: "unknown",
    label: "Unknown",
  },
];
const SAMPLE_BPM_OPTIONS = [
  60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160,
].map((value) => ({ value: String(value), label: `${value} BPM` }));

export function formatSampleLoudness(loudness) {
  if (loudness == null) return "Unknown";
  const value = Number(loudness);
  return Number.isFinite(value) ? `${value.toFixed(1)} LUFS` : "Unknown";
}

export function SampleReviewAction({
  sample,
  saving,
  onUpdate,
  onReview,
}) {
  if (isSampleReviewed(sample)) return null;

  const displayTitle = sample.title?.trim() || sample.filename;

  async function review() {
    if (sample.bpm != null) {
      await onUpdate(sample.id, {
        bpm: Math.round(sample.bpm / 10) * 10,
      });
    }
    await onReview();
  }

  return (
    <ActionIcon
      variant="subtle"
      aria-label={`Mark ${displayTitle} as reviewed`}
      title="Accept BPM and mark as reviewed"
      disabled={saving}
      onClick={review}
    >
      <IconMusicQuestion
        size={20}
        stroke={1.8}
        aria-hidden="true"
      />
    </ActionIcon>
  );
}

export function SampleEditorActions({
  sample,
  saving,
  reanalysing,
  onDuplicate,
  onReanalyse,
  onDelete,
}) {
  return (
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
        color="blue"
        variant="light"
        leftSection={<IconRefresh size={18} />}
        disabled={saving || reanalysing}
        loading={reanalysing}
        onClick={onReanalyse}
      >
        Re-analyse
      </Button>
      <Button
        color="red"
        variant="light"
        leftSection={<IconTrash size={18} />}
        disabled={saving}
        onClick={onDelete}
      >
        Delete sample
      </Button>
    </Group>
  );
}

export default function SampleEditorDrawer({
  sample,
  opened,
  saving,
  categories,
  songs,
  onClose,
  onUpdate,
  onInheritSongMetadata,
  onTagsChange,
  onAssignSong,
  onRemoveSong,
  onCreateSong,
  onReview,
  onConfirmBpm,
  onReanalyse,
  onDuplicate,
  onDelete,
  onPreviewPlaybackStart,
  stopPreviewPlaybackToken = 0,
}) {
  const [editingTitle, setEditingTitle] = useState(false);
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [deleteConfirmationOpen, setDeleteConfirmationOpen] = useState(false);
  const [reanalyseConfirmationOpen, setReanalyseConfirmationOpen] = useState(false);
  const [reanalysing, setReanalysing] = useState(false);
  const [reanalysisResult, setReanalysisResult] = useState(null);

  useEffect(() => {
    setEditingTitle(false);
    setTitle(sample?.title?.trim() || sample?.filename || "");
    setNotes(sample?.notes ?? "");
    setReanalysisResult(null);
    setReanalyseConfirmationOpen(false);
  }, [sample]);

  if (!sample) return null;

  const displayTitle = sample.title?.trim() || sample.filename;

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
      radius="xl"
      withCloseButton
      closeButtonProps={{ "aria-label": "Close sample editor", title: "Close" }}
      styles={{
        content: { borderRadius: 0, overflow: "hidden", height: "85vh" },
        body: { height: "calc(85vh - 60px)", padding: 0, overflow: "hidden" },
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
                <SampleReviewAction
                  sample={sample}
                  saving={saving}
                  onUpdate={onUpdate}
                  onReview={onReview}
                />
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
              key={sample.id}
              sample={sample}
              saving={saving}
              onUpdate={onUpdate}
              onPlaybackStart={onPreviewPlaybackStart}
              stopPlaybackToken={stopPreviewPlaybackToken}
            />

            <Box
              style={{
                display: "flex",
                alignItems: "flex-end",
                flexWrap: "nowrap",
                gap: 4,
                width: "100%",
              }}
            >
              <Box
                style={{
                  display: "flex",
                  alignItems: "flex-end",
                  flex: "1 1 65%",
                  flexWrap: "nowrap",
                  gap: 4,
                  minWidth: 0,
                  overflowX: "auto",
                }}
              >
                <Group
                  gap={4}
                  wrap="nowrap"
                  align="flex-end"
                  style={{ flex: "0 0 auto" }}
                >
                  <TapTempo
                    key={sample.id}
                    options={SAMPLE_BPM_OPTIONS}
                    disabled={saving}
                    onApply={(value) =>
                      onUpdate(sample.id, { bpm: value })
                    }
                  />
                  <Select
                    style={{ flex: "0 1 88px", minWidth: 72 }}
                    styles={{
                      input: {
                        color: beatConfidenceColor(sample.beat_confidence)
                          ? `var(--mantine-color-${beatConfidenceColor(sample.beat_confidence).replace(".", "-")})`
                          : undefined,
                      },
                    }}
                    label="BPM"
                    placeholder="No BPM"
                    data={SAMPLE_BPM_OPTIONS}
                    value={sample.bpm != null ? String(Math.round(sample.bpm / 10) * 10) : null}
                    disabled={saving}
                    clearable
                    onChange={(value) => onUpdate(sample.id, { bpm: value ? Number(value) : null })}
                  />
                  {sample.song?.bpm != null && sample.bpm !== sample.song.bpm && (
                    <ActionIcon
                      type="button"
                      size={36}
                      variant="light"
                      disabled={saving}
                      onClick={() => onInheritSongMetadata(
                        sample.id,
                        { bpm: true, timeSignature: false },
                      )}
                      aria-label={`Use song BPM ${Math.round(sample.song.bpm)} BPM`}
                      title={`Use song BPM (${Math.round(sample.song.bpm)} BPM)`}
                    >
                      <IconArrowBadgeLeft size={20} stroke={1.8} aria-hidden="true" />
                    </ActionIcon>
                  )}
                  {sample.bpm != null &&
                  sample.beat_confidence != null && (
                    <ActionIcon
                      type="button"
                      size={36}
                      variant="subtle"
                      color="green"
                      disabled={saving}
                      onClick={() => onConfirmBpm(sample.id)}
                      aria-label={`Confirm BPM ${sample.bpm} BPM`}
                      title={`Confirm ${sample.bpm} BPM`}
                    >
                      <IconCheck
                        size={20}
                        stroke={1.8}
                        aria-hidden="true"
                      />
                    </ActionIcon>
                  )}
                </Group>

                <Group
                  gap={4}
                  wrap="nowrap"
                  align="flex-end"
                  style={{ flex: "0 1 130px", minWidth: 94 }}
                >
                  <Select
                    style={{ flex: 1, minWidth: 0 }}
                    label="Time signature"
                    data={TIME_SIGNATURE_OPTIONS}
                    value={
                      sample.time_signature &&
                      sample.time_signature.trim() !== ""
                        ? sample.time_signature
                        : "Unknown"
                    }
                    disabled={saving}
                    allowDeselect={false}
                    onChange={(value) => onUpdate(sample.id, { time_signature: value ?? "unknown" })}
                  />
                  {sample.song?.time_signature &&
                    sample.song.time_signature !== "unknown" &&
                    sample.time_signature !== sample.song.time_signature && (
                      <ActionIcon
                        type="button"
                        size={36}
                        variant="light"
                        disabled={saving}
                        onClick={() => onInheritSongMetadata(
                          sample.id,
                          { bpm: false, timeSignature: true },
                        )}
                        aria-label={`Use song time signature ${sample.song.time_signature}`}
                        title={`Use song time signature (${sample.song.time_signature})`}
                      >
                        <IconArrowBadgeLeft size={20} stroke={1.8} aria-hidden="true" />
                      </ActionIcon>
                    )}
                </Group>
                <TextInput
                  label="Loudness"
                  value={formatSampleLoudness(sample.loudness_lufs)}
                  readOnly
                  variant="filled"
                  style={{ flex: "0 1 108px", minWidth: 88 }}
                />
              </Box>
              <Textarea
                label="Notes"
                placeholder="Add notes about this sample"
                value={notes}
                disabled={saving}
                autosize
                minRows={1}
                maxRows={3}
                onChange={(event) => setNotes(event.target.value)}
                onBlur={saveNotes}
                style={{ flex: "0 0 35%", minWidth: 0 }}
              />
            </Box>

            <SongPicker
              sample={sample}
              songs={songs}
              busy={saving}
              onAssign={onAssignSong}
              onRemove={onRemoveSong}
              onCreate={onCreateSong}
            />

            <TagWall
              item={sample}
              categories={categories}
              saving={saving}
              onTagsChange={onTagsChange}
            />
          </Stack>
        </Box>

        <SampleEditorActions
          sample={sample}
          saving={saving}
          reanalysing={reanalysing}
          onDuplicate={onDuplicate}
          onReanalyse={() => setReanalyseConfirmationOpen(true)}
          onDelete={() => setDeleteConfirmationOpen(true)}
        />
      </Stack>

      <Modal
        opened={reanalyseConfirmationOpen}
        onClose={() => setReanalyseConfirmationOpen(false)}
        title="Re-analyse this sample?"
        centered
      >
        <Stack>
          <Text>The audio will be analysed again.</Text>
          <Text size="sm" c="dimmed">
            Manual or song-inherited BPM will be preserved. Time signature will
            not be changed.
          </Text>
          <Group justify="flex-end">
            <Button
              variant="default"
              disabled={reanalysing}
              onClick={() => setReanalyseConfirmationOpen(false)}
            >
              Cancel
            </Button>
            <Button
              color="blue"
              leftSection={<IconRefresh size={18} />}
              loading={reanalysing}
              onClick={async () => {
                setReanalysing(true);
                setReanalysisResult(null);
                try {
                  const response = await onReanalyse(sample.id);
                  setReanalysisResult(response.analysis);
                  setReanalyseConfirmationOpen(false);
                } catch (error) {
                  setReanalysisResult({ analysis_error: error.message });
                  setReanalyseConfirmationOpen(false);
                } finally {
                  setReanalysing(false);
                }
              }}
            >
              Re-analyse
            </Button>
          </Group>
        </Stack>
      </Modal>

      {reanalysisResult && (
        <Alert
          color={
            reanalysisResult.analysis_error
              ? "red"
              : reanalysisResult.bpm_preserved_because
                ? "blue"
                : "green"
          }
          title="Re-analysis complete"
          withCloseButton
          onClose={() => setReanalysisResult(null)}
          style={{
            position: "absolute",
            bottom: 72,
            left: "var(--mantine-spacing-sm)",
            right: "var(--mantine-spacing-sm)",
            zIndex: 1,
          }}
        >
          {reanalysisResult.analysis_error
            ? reanalysisResult.analysis_error
            : reanalysisResult.bpm_preserved_because
              ? `Measured: ${reanalysisResult.bpm_detected?.toFixed(1)} BPM. Stored BPM preserved (${reanalysisResult.bpm_preserved_because}).`
              : `BPM updated: ${reanalysisResult.bpm_detected?.toFixed(1)}`}
        </Alert>
      )}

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

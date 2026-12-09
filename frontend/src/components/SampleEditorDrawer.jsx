import {
  Accordion,
  ActionIcon,
  Alert,
  Box,
  Button,
  Drawer,
  Group,
  Modal,
  Paper,
  Select,
  Stack,
  Text,
  Textarea,
  TextInput,
  Title,
} from "@mantine/core";
import {
  IconCheck,
  IconArrowUp,
  IconCopy,
  IconEdit,
  IconMusicQuestion,
  IconRefresh,
  IconRotate,
  IconTrash,
  IconX,
} from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import SamplePreviewEditor from "./SamplePreviewEditor";
import SongPicker from "./SongPicker";
import TagWall from "./TagWall";
import TapTempo from "./TapTempo";
import { beatConfidenceColor } from "../utils/confidenceColor";
import { isSampleReviewed } from "../utils/sampleReview";
import { previewDuration } from "../audio/previewRange";

const TIME_SIGNATURE_OPTIONS = [
  "4/4",
  "3/4",
  "6/8",
  "2/4",
  { value: "unknown", label: "??" },
];
const BPM_VALUES = [
  60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200,
];

function displayTitle(sample) {
  return sample?.title?.trim() || sample?.filename || "";
}

function canonicalTimeSignature(value) {
  return value?.trim().toLocaleLowerCase() === "unknown" || !value
    ? "unknown"
    : value;
}

function draftFromSample(sample) {
  return {
    title: displayTitle(sample),
    bpm: sample?.bpm ?? null,
    time_signature: canonicalTimeSignature(sample?.time_signature),
    notes: sample?.notes ?? "",
  };
}

function draftPayload(sample, draft) {
  const payload = {};
  const nextTitle = draft.title.trim() || null;
  const nextNotes = draft.notes.trim() || null;

  if (draft.title.trim() !== displayTitle(sample)) payload.title = nextTitle;
  if (draft.bpm !== sample.bpm) payload.bpm = draft.bpm;
  if (draft.time_signature !== canonicalTimeSignature(sample.time_signature)) {
    payload.time_signature = draft.time_signature;
  }
  if (nextNotes !== (sample.notes ?? null)) payload.notes = nextNotes;
  return payload;
}

export function sampleBpmOptions(currentBpm, songBpm) {
  const values = [...BPM_VALUES];
  if (currentBpm != null && !values.includes(currentBpm)) {
    values.unshift(currentBpm);
  }
  return [
    { value: "none", label: "--" },
    ...values.map((value) => ({
      value: String(value),
      label: value === songBpm ? `${value} ★` : String(value),
    })),
  ];
}

function resetTitle(filename) {
  const name = filename?.split("/").pop() ?? "";
  return name.replace(/\.[^.]+$/, "") || name;
}

function formatDuration(seconds) {
  if (seconds == null || !Number.isFinite(Number(seconds))) return "Unknown";

  const totalSeconds = Math.max(0, Math.round(Number(seconds)));
  const minutes = Math.floor(totalSeconds / 60);
  const remainingSeconds = totalSeconds % 60;

  return minutes > 0
    ? `${minutes}:${String(remainingSeconds).padStart(2, "0")}`
    : `${remainingSeconds}s`;
}

export function SampleReviewAction({ sample, saving, onUpdate, onReview }) {
  if (isSampleReviewed(sample) || !onReview) return null;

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
      aria-label={`Mark ${displayTitle(sample)} as reviewed`}
      title="Accept BPM and mark as reviewed"
      disabled={saving}
      onClick={review}
    >
      <IconMusicQuestion size={20} stroke={1.8} aria-hidden="true" />
    </ActionIcon>
  );
}

export function SampleInformation({
  sample,
  saving,
  onUpdate,
  onEditStateChange,
  onDiscardRequest,
  onClose,
  onReview,
  onUpdateSong,
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(() => draftFromSample(sample));
  const [saveError, setSaveError] = useState(null);
  const payload = useMemo(() => draftPayload(sample, draft), [draft, sample]);
  const dirty = Object.keys(payload).length > 0;
  const songBpm = sample.song?.bpm;
  const totalDuration = Number(sample.duration_seconds);
  const previewDurationSeconds = previewDuration(sample);
  const durationText = formatDuration(previewDurationSeconds);
  const totalDurationText = Number.isFinite(totalDuration)
    ? formatDuration(totalDuration)
    : "Unknown";
  const createdText = sample.created_at
    ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
        new Date(sample.created_at),
      )
    : "Unknown";
  const bpmOptions = useMemo(
    () => sampleBpmOptions(sample.bpm, songBpm),
    [sample.bpm, songBpm],
  );

  useEffect(() => {
    setEditing(false);
    setDraft(draftFromSample(sample));
    setSaveError(null);
  }, [sample.id]);

  useEffect(() => {
    onEditStateChange?.({
      dirty,
      editing,
      setResetTitle(nextTitle) {
        setDraft((current) => ({ ...current, title: nextTitle }));
      },
    });
  }, [dirty, editing, onEditStateChange]);

  function enterEditMode() {
    setDraft(draftFromSample(sample));
    setSaveError(null);
    setEditing(true);
  }

  function requestCancel() {
    if (dirty) {
      onDiscardRequest?.(() => {
        setDraft(draftFromSample(sample));
        setSaveError(null);
        setEditing(false);
      });
      return;
    }
    setEditing(false);
  }

  async function save() {
    if (!dirty) {
      setEditing(false);
      return;
    }
    setSaveError(null);
    try {
      await onUpdate(sample.id, payload);
      setEditing(false);
    } catch (error) {
      setSaveError(error.message);
    }
  }

  return (
    <Paper component="section" withBorder p="md" className="sample-information">
      <Stack gap="sm">
        {!editing ? (
          <>
            <Group justify="space-between" align="flex-start" wrap="nowrap">
              <Title order={2} size="h4" style={{ minWidth: 0, flex: 1 }}>
                {displayTitle(sample)}
              </Title>
              <Group gap={4} wrap="nowrap">
                <ActionIcon
                  variant="subtle"
                  aria-label="Edit sample information"
                  title="Edit sample information"
                  onClick={enterEditMode}
                >
                  <IconEdit size={18} aria-hidden="true" />
                </ActionIcon>
                <SampleReviewAction
                  sample={sample}
                  saving={saving}
                  onUpdate={onUpdate}
                  onReview={onReview}
                />
                {sample.song && onUpdateSong && (
                  <ActionIcon
                    variant="subtle"
                    aria-label={`Make ${sample.song.title} inherit BPM and time signature`}
                    title="Song inherit BPM and Time Signature"
                    disabled={saving}
                    onClick={() => onUpdateSong(sample.song.id, {
                      bpm: sample.bpm == null
                        ? null
                        : Math.round(sample.bpm / 10) * 10,
                      time_signature: canonicalTimeSignature(
                        sample.time_signature,
                      ),
                    })}
                  >
                    <IconArrowUp size={18} stroke={1.8} aria-hidden="true" />
                  </ActionIcon>
                )}
                <ActionIcon
                  variant="subtle"
                  aria-label="Close sample editor"
                  title="Close"
                  onClick={onClose}
                >
                  <IconX size={18} aria-hidden="true" />
                </ActionIcon>
              </Group>
            </Group>
            <div className="sample-information-view">
              <Text
                fw={650}
                style={{
                  color: beatConfidenceColor(sample.beat_confidence)
                    ? `var(--mantine-color-${beatConfidenceColor(sample.beat_confidence).replace(".", "-")})`
                    : undefined,
                }}
              >
                {sample.bpm != null ? `${sample.bpm} BPM` : "-- BPM"}
              </Text>
              <Text fw={650}>
                {sample.time_signature ?? "??"}
              </Text>
              {sample.notes?.trim() && (
                <Text size="sm" className="sample-information-notes">
                  {sample.notes}
                </Text>
              )}
            </div>
            <Text size="sm" c="dimmed" className="sample-information-details">
              Created: {createdText} &nbsp; Duration: {durationText}
              {Math.round(previewDurationSeconds) !== Math.round(totalDuration)
                && totalDurationText !== "Unknown"
                ? ` (${totalDurationText} total)`
                : ""}
            </Text>
          </>
        ) : (
          <>
            <Group align="flex-end" wrap="nowrap">
              <TextInput
                label="Title"
                value={draft.title}
                autoFocus
                disabled={saving}
                onChange={(event) => {
                  const value = event.currentTarget.value;
                  setDraft((current) => ({
                    ...current,
                    title: value,
                  }));
                }}
                rightSection={draft.title ? (
                  <ActionIcon
                    variant="subtle"
                    color="gray"
                    size="sm"
                    aria-label="Clear sample title"
                    title="Clear title"
                    disabled={saving}
                    onClick={() => {
                      setDraft((current) => ({
                        ...current,
                        title: "",
                      }));
                    }}
                  >
                    <IconX size={16} aria-hidden="true" />
                  </ActionIcon>
                ) : undefined}
                style={{ flex: 1, minWidth: 0 }}
              />
              <ActionIcon
                size="lg"
                variant="light"
                color="green"
                aria-label="Save sample information"
                title="Save"
                loading={saving}
                onClick={save}
              >
                <IconCheck size={20} aria-hidden="true" />
              </ActionIcon>
              <ActionIcon
                size="lg"
                variant="subtle"
                aria-label="Cancel sample information editing"
                title="Cancel"
                disabled={saving}
                onClick={requestCancel}
              >
                <IconX size={20} aria-hidden="true" />
              </ActionIcon>
            </Group>

            <div className="sample-information-edit-fields">
              <Select
                label="BPM"
                data={bpmOptions}
                value={draft.bpm == null ? "none" : String(draft.bpm)}
                onChange={(value) =>
                  setDraft((current) => ({
                    ...current,
                    bpm: value === "none" || value == null
                      ? null
                      : Number(value),
                  }))
                }
                allowDeselect={false}
                disabled={saving}
              />
              <Select
                label="Time"
                data={TIME_SIGNATURE_OPTIONS}
                value={draft.time_signature}
                onChange={(value) =>
                  setDraft((current) => ({
                    ...current,
                    time_signature: value ?? "unknown",
                  }))
                }
                allowDeselect={false}
                disabled={saving}
              />
              <Textarea
                label="Notes"
                placeholder="Enter sample notes here...."
                value={draft.notes}
                disabled={saving}
                minRows={2}
                rows={4}
                onChange={(event) => {
                  const value = event.currentTarget.value;
                  setDraft((current) => ({
                    ...current,
                    notes: value,
                  }));
                }}
              />
            </div>

            <TapTempo
              key={sample.id}
              options={BPM_VALUES.map((value) => ({ value: String(value) }))}
              disabled={saving}
              onApply={(value) =>
                setDraft((current) => ({ ...current, bpm: value }))
              }
            />
            {saveError && (
              <Text size="sm" c="red" role="alert">
                {saveError}
              </Text>
            )}
          </>
        )}
      </Stack>
    </Paper>
  );
}

export function AdvancedSampleActions({
  sample,
  saving,
  reanalysing,
  onDuplicate,
  onReanalyse,
  onDelete,
  onResetName,
}) {
  return (
    <Accordion className="sample-advanced">
      <Accordion.Item value="advanced">
        <Accordion.Control>Advanced</Accordion.Control>
        <Accordion.Panel>
          <Box className="sample-advanced-grid">
            <Button
              color="red"
              variant="light"
              leftSection={<IconTrash size={18} />}
              disabled={saving}
              onClick={onDelete}
            >
              Delete
            </Button>
            <Button
              color="green"
              variant="light"
              leftSection={<IconCopy size={18} />}
              disabled={saving}
              onClick={() => onDuplicate(sample)}
            >
              Duplicate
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
              variant="light"
              leftSection={<IconRotate size={18} />}
              disabled={saving}
              onClick={onResetName}
            >
              Reset name
            </Button>
          </Box>
        </Accordion.Panel>
      </Accordion.Item>
    </Accordion>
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
  onTagsChange,
  onAssignSong,
  onRemoveSong,
  onCreateSong,
  onLeaveUnassigned,
  onReturnToInbox,
  onReview,
  onUpdateSong,
  onReanalyse,
  onDuplicate,
  onDelete,
  stopPreviewPlaybackToken = 0,
}) {
  const [deleteConfirmationOpen, setDeleteConfirmationOpen] = useState(false);
  const [resetNameConfirmationOpen, setResetNameConfirmationOpen] = useState(false);
  const [reanalyseConfirmationOpen, setReanalyseConfirmationOpen] = useState(false);
  const [unsavedConfirmationOpen, setUnsavedConfirmationOpen] = useState(false);
  const [pendingDiscard, setPendingDiscard] = useState(null);
  const [reanalysing, setReanalysing] = useState(false);
  const [reanalysisResult, setReanalysisResult] = useState(null);
  const [editState, setEditState] = useState({ dirty: false, editing: false });

  useEffect(() => {
    setDeleteConfirmationOpen(false);
    setResetNameConfirmationOpen(false);
    setReanalyseConfirmationOpen(false);
    setUnsavedConfirmationOpen(false);
    setPendingDiscard(null);
    setReanalysisResult(null);
    setEditState({ dirty: false, editing: false });
  }, [sample?.id]);

  if (!sample) return null;

  function requestDiscard(action) {
    if (!editState.dirty) {
      action();
      return;
    }
    setPendingDiscard(() => action);
    setUnsavedConfirmationOpen(true);
  }

  function closeDrawer() {
    requestDiscard(onClose);
  }

  async function resetName() {
    const nextTitle = resetTitle(sample.filename);
    try {
      if (editState.editing) {
        editState.setResetTitle?.(nextTitle);
      } else {
        await onUpdate(sample.id, { title: nextTitle });
      }
      setResetNameConfirmationOpen(false);
    } catch (error) {
      setReanalysisResult({ analysis_error: error.message });
    }
  }

  return (
    <Drawer
      opened={opened}
      onClose={closeDrawer}
      position="bottom"
      size="85dvh"
      radius="xl"
      withCloseButton={false}
      styles={{
        content: { overflow: "hidden", height: "85vh" },
        body: { height: "85vh", padding: 0, overflow: "hidden" },
      }}
    >
      <Stack gap={0} style={{ height: "100%" }}>
        <Box className="sample-editor-scroll">
          <Stack gap="md">
            <SampleInformation
              sample={sample}
              saving={saving}
              onUpdate={onUpdate}
              onEditStateChange={setEditState}
              onDiscardRequest={requestDiscard}
              onClose={closeDrawer}
              onReview={onReview}
              onUpdateSong={onUpdateSong}
            />

            <Paper component="section" withBorder p="md">
              <SamplePreviewEditor
                key={sample.id}
                sample={sample}
                saving={saving}
                onUpdate={onUpdate}
                stopPlaybackToken={stopPreviewPlaybackToken}
              />
            </Paper>

            <Paper component="section" withBorder p="md">
              <TagWall
                item={sample}
                categories={categories}
                saving={saving}
                onTagsChange={onTagsChange}
              />
            </Paper>

            <Paper component="section" withBorder p="md">
              <SongPicker
                sample={sample}
                songs={songs}
                busy={saving}
                onAssign={onAssignSong}
                onRemove={onRemoveSong}
                onCreate={onCreateSong}
                onLeaveUnassigned={onLeaveUnassigned}
                onReturnToInbox={onReturnToInbox}
              />
            </Paper>

            <AdvancedSampleActions
              sample={sample}
              saving={saving}
              reanalysing={reanalysing}
              onDuplicate={() =>
                requestDiscard(() => onDuplicate(sample))
              }
              onReanalyse={() => setReanalyseConfirmationOpen(true)}
              onDelete={() => requestDiscard(
                () => setDeleteConfirmationOpen(true)
              )}
              onResetName={() => setResetNameConfirmationOpen(true)}
            />
          </Stack>
        </Box>
      </Stack>

      <Modal
        opened={unsavedConfirmationOpen}
        onClose={() => setUnsavedConfirmationOpen(false)}
        title="Unsaved changes"
        centered
      >
        <Stack>
          <Text>Discard your changes?</Text>
          <Group justify="flex-end">
            <Button
              color="red"
              variant="light"
              onClick={() => {
                const action = pendingDiscard;
                setUnsavedConfirmationOpen(false);
                setPendingDiscard(null);
                action?.();
              }}
            >
              Discard
            </Button>
            <Button onClick={() => setUnsavedConfirmationOpen(false)}>
              Continue editing
            </Button>
          </Group>
        </Stack>
      </Modal>

      <Modal
        opened={resetNameConfirmationOpen}
        onClose={() => setResetNameConfirmationOpen(false)}
        title="Reset sample name?"
        centered
      >
        <Stack>
          <Text>
            Set the title to “{resetTitle(sample.filename)}”?
          </Text>
          <Group justify="flex-end">
            <Button
              variant="default"
              onClick={() => setResetNameConfirmationOpen(false)}
            >
              Cancel
            </Button>
            <Button
              leftSection={<IconRotate size={18} />}
              loading={saving}
              onClick={resetName}
            >
              Reset name
            </Button>
          </Group>
        </Stack>
      </Modal>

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
          color={reanalysisResult.analysis_error ? "red" : "green"}
          title={reanalysisResult.analysis_error
            ? "Re-analysis failed"
            : "Re-analysis complete"}
          withCloseButton
          onClose={() => setReanalysisResult(null)}
          className="sample-reanalysis-result"
        >
          {reanalysisResult.analysis_error
            ?? `BPM: ${reanalysisResult.bpm_detected ?? "unchanged"}; loudness updated: ${reanalysisResult.loudness_updated ? "yes" : "no"}.`}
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
            Delete “{displayTitle(sample)}”? The audio file will only be removed
            if no other sample references it. Its processed hash will be retained.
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

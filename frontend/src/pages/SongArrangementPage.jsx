import {
  ActionIcon,
  Alert,
  Button,
  Container,
  Group,
  Loader,
  Paper,
  Stack,
  Switch,
  Text,
  Textarea,
  TextInput,
  Title,
} from "@mantine/core";
import {
  IconArrowLeft,
  IconArrowDown,
  IconArrowUp,
  IconCheck,
  IconCopy,
  IconX,
} from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import SamplePreviewEditor from "../components/SamplePreviewEditor";
import TagWall from "../components/TagWall";
import { useServerStatus } from "../context/ServerStatusContext";
import { libraryRepository } from "../data/libraryRepository";
import { samplesRepository } from "../data/samplesRepository";
import { songsRepository } from "../data/songsRepository";
import { isHiddenSongSample, sampleStatus } from "../utils/sampleStatus";

function displayTitle(sample) {
  return sample.title?.trim() || sample.filename || "Untitled sample";
}

function sampleStatusIsRedundant(sample) {
  return sampleStatus(sample) === "Redundant";
}

export function ArrangementSample({
  sample,
  categories,
  saving,
  canMoveUp,
  canMoveDown,
  onMoveUp,
  onMoveDown,
  onDuplicate,
  onUpdate,
  onTagsChange,
}) {
  const [title, setTitle] = useState(displayTitle(sample));
  const [notes, setNotes] = useState(sample.notes ?? "");
  const [saveError, setSaveError] = useState(null);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setTitle(displayTitle(sample));
    setNotes(sample.notes ?? "");
    setDirty(false);
    setSaveError(null);
  }, [sample.id]);

  useEffect(() => {
    if (!dirty) {
      setTitle(displayTitle(sample));
      setNotes(sample.notes ?? "");
    }
  }, [sample.title, sample.notes, dirty]);

  async function save() {
    setSaveError(null);
    try {
      const updated = await onUpdate(sample.id, {
        title: title.trim() || null,
        notes: notes.trim() || null,
      });
      setTitle(displayTitle(updated));
      setNotes(updated.notes ?? "");
      setDirty(false);
    } catch (error) {
      setSaveError(error.message);
    }
  }

  function discard() {
    setTitle(displayTitle(sample));
    setNotes(sample.notes ?? "");
    setDirty(false);
  }

  return (
    <Paper withBorder p="md" className="song-arrangement-sample">
      <Stack gap="sm">
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          <TextInput
            aria-label={`Title for ${displayTitle(sample)}`}
            value={title}
            disabled={saving}
            onChange={(event) => {
              setTitle(event.currentTarget.value);
              setDirty(true);
            }}
            rightSection={title ? (
              <ActionIcon
                variant="subtle"
                color="gray"
                size="sm"
                aria-label={`Clear title for ${displayTitle(sample)}`}
                title="Clear title"
                disabled={saving}
                onClick={() => {
                  setTitle("");
                  setDirty(true);
                }}
              >
                <IconX size={16} aria-hidden="true" />
              </ActionIcon>
            ) : undefined}
            style={{ flex: 1, minWidth: 0 }}
          />
          <Group gap={4} wrap="nowrap">
            {dirty && (
              <>
                <ActionIcon
                  size="lg"
                  variant="light"
                  color="green"
                  aria-label={`Save details for ${displayTitle(sample)}`}
                  title="Save"
                  loading={saving}
                  onClick={save}
                >
                  <IconCheck size={20} />
                </ActionIcon>
                <ActionIcon
                  size="lg"
                  variant="subtle"
                  aria-label={`Discard details for ${displayTitle(sample)}`}
                  title="Discard"
                  disabled={saving}
                  onClick={discard}
                >
                  <IconX size={20} />
                </ActionIcon>
              </>
            )}
            {canMoveUp && (
              <ActionIcon
                variant="subtle"
                aria-label={`Move ${displayTitle(sample)} up`}
                title="Move up"
                disabled={saving}
                onClick={onMoveUp}
              >
                <IconArrowUp size={18} />
              </ActionIcon>
            )}
            {canMoveDown && (
              <ActionIcon
                variant="subtle"
                aria-label={`Move ${displayTitle(sample)} down`}
                title="Move down"
                disabled={saving}
                onClick={onMoveDown}
              >
                <IconArrowDown size={18} />
              </ActionIcon>
            )}
            <ActionIcon
              variant="subtle"
              aria-label={`Duplicate ${displayTitle(sample)}`}
              title="Duplicate"
              disabled={saving}
              onClick={onDuplicate}
            >
              <IconCopy size={18} />
            </ActionIcon>
          </Group>
        </Group>

        <Textarea
          label="Notes"
          value={notes}
          minRows={2}
          disabled={saving}
          onChange={(event) => {
            setNotes(event.currentTarget.value);
            setDirty(true);
          }}
        />

        {saveError && (
          <Text size="sm" c="red" role="alert">{saveError}</Text>
        )}

        <SamplePreviewEditor
          key={sample.id}
          sample={sample}
          saving={saving}
          onUpdate={onUpdate}
        />

        <TagWall
          item={sample}
          categories={categories}
          saving={saving}
          onTagsChange={onTagsChange}
        />
      </Stack>
    </Paper>
  );
}

export default function SongArrangementPage() {
  const { songId } = useParams();
  const navigate = useNavigate();
  const { serverAvailable } = useServerStatus();
  const [song, setSong] = useState(null);
  const [samples, setSamples] = useState([]);
  const [tagCategories, setTagCategories] = useState([]);
  const [songTitle, setSongTitle] = useState("");
  const [songNotes, setSongNotes] = useState("");
  const [songShorthand, setSongShorthand] = useState("");
  const [savingSong, setSavingSong] = useState(false);
  const [savingSampleId, setSavingSampleId] = useState(null);
  const [showHiddenAndRedundant, setShowHiddenAndRedundant] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  async function reload() {
    const data = await libraryRepository.loadSong(songId);
    setSong(data.song);
    setSamples(data.samples);
    setTagCategories(data.tagCategories);
  }

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await libraryRepository.loadSong(songId, {
          signal: controller.signal,
        });
        setSong(data.song);
        setSongTitle(data.song.title);
        setSongNotes(data.song.notes ?? "");
        setSongShorthand(
          data.song.shorthand_name
            ?? data.song.short_name
            ?? data.song.shorthand
            ?? "",
        );
        setSamples(data.samples);
        setTagCategories(data.tagCategories);
      } catch (loadError) {
        if (loadError?.name !== "AbortError") {
          setError(loadError.message);
        }
      } finally {
        setLoading(false);
      }
    }
    if (serverAvailable) load();
    return () => controller.abort();
  }, [songId, serverAvailable]);

  useEffect(() => {
    if (!song) return;
    setSongTitle(song.title);
    setSongNotes(song.notes ?? "");
    setSongShorthand(
      song.shorthand_name ?? song.short_name ?? song.shorthand ?? "",
    );
  }, [song?.id]);

  const arrangementCategories = useMemo(
    () => tagCategories.filter(
      (category) => ["Purpose", "Sample Status"].includes(category.name),
    ),
    [tagCategories],
  );

  const activeSamples = useMemo(
    () => samples
      .filter((sample) => {
        const status = sampleStatus(sample);
        if (status === "Hidden" || status === "Redundant") {
          return showHiddenAndRedundant;
        }
        return true;
      })
      .filter((sample) => !isHiddenSongSample(sample)
        || showHiddenAndRedundant),
    [samples, showHiddenAndRedundant],
  );

  const displayedActive = useMemo(
    () => activeSamples
      .filter((sample) => !isHiddenSongSample(sample))
      .sort((first, second) => (
        (first.song_order ?? Number.MAX_SAFE_INTEGER)
        - (second.song_order ?? Number.MAX_SAFE_INTEGER)
        || String(first.created_at).localeCompare(String(second.created_at))
        || first.id - second.id
      )),
    [activeSamples],
  );

  const hiddenAndRedundant = useMemo(
    () => activeSamples
      .filter((sample) => isHiddenSongSample(sample))
      .sort((first, second) => first.id - second.id),
    [activeSamples],
  );

  const arrangedSamples = [...displayedActive, ...hiddenAndRedundant];
  const songDirty =
    songTitle !== (song?.title ?? "")
    || songNotes !== (song?.notes ?? "")
    || songShorthand !== (
      song?.shorthand_name ?? song?.short_name ?? song?.shorthand ?? ""
    );

  const hiddenCount = samples.filter(
    (sample) => sampleStatus(sample) === "Hidden",
  ).length;
  const redundantCount = samples.filter(
    (sample) => sampleStatus(sample) === "Redundant",
  ).length;

  async function saveSong() {
    setSavingSong(true);
    setError(null);
    try {
      const updated = await songsRepository.update(song.id, {
        title: songTitle.trim(),
        notes: songNotes.trim() || null,
        shorthand_name: songShorthand.trim() || null,
      });
      setSong(updated);
      setSongTitle(updated.title);
      setSongNotes(updated.notes ?? "");
      setSongShorthand(
        updated.shorthand_name
          ?? updated.short_name
          ?? updated.shorthand
          ?? "",
      );
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSavingSong(false);
    }
  }

  function discardSong() {
    setSongTitle(song.title);
    setSongNotes(song.notes ?? "");
    setSongShorthand(
      song.shorthand_name ?? song.short_name ?? song.shorthand ?? "",
    );
  }

  async function updateSample(sampleId, changes) {
    setSavingSampleId(sampleId);
    setError(null);
    try {
      const updated = await samplesRepository.update(sampleId, changes);
      setSamples((current) => current.map((sample) =>
        sample.id === sampleId ? updated : sample
      ));
      return updated;
    } catch (updateError) {
      setError(updateError.message);
      throw updateError;
    } finally {
      setSavingSampleId(null);
    }
  }

  async function updateTags(sampleId, categoryId, tagIds) {
    setSavingSampleId(sampleId);
    setError(null);
    try {
      await samplesRepository.updateTags(sampleId, categoryId, tagIds);
      await reload();
    } catch (updateError) {
      setError(updateError.message);
    } finally {
      setSavingSampleId(null);
    }
  }

  async function duplicateSample(sample) {
    setSavingSampleId(sample.id);
    setError(null);
    try {
      await samplesRepository.duplicate(sample.id);
      await reload();
    } catch (duplicateError) {
      setError(duplicateError.message);
    } finally {
      setSavingSampleId(null);
    }
  }

  async function moveSample(sampleId, direction) {
    const index = displayedActive.findIndex((sample) => sample.id === sampleId);
    const targetIndex = index + direction;
    if (index < 0 || targetIndex < 0 || targetIndex >= displayedActive.length) return;

    const next = [...displayedActive];
    [next[index], next[targetIndex]] = [next[targetIndex], next[index]];
    const nextIds = next.map((sample) => sample.id);

    setSamples((current) => {
      const byId = new Map(current.map((sample) => [sample.id, sample]));
      return current.map((sample) => {
        const position = nextIds.indexOf(sample.id);
        return position >= 0
          ? { ...byId.get(sample.id), song_order: position + 1 }
          : sample;
      });
    });

    setSavingSampleId(sampleId);
    setError(null);
    try {
      await songsRepository.reorder(songId, nextIds);
    } catch (reorderError) {
      setError(reorderError.message);
      await reload().catch(() => {});
    } finally {
      setSavingSampleId(null);
    }
  }

  if (!serverAvailable) {
    return (
      <Container size="sm" py="xl">
        <Alert color="yellow">The server is unavailable.</Alert>
      </Container>
    );
  }

  if (loading) {
    return (
      <Container size="sm" py="xl">
        <Group justify="center"><Loader /></Group>
      </Container>
    );
  }

  if (!song) {
    return (
      <Container size="sm" py="xl">
        <Alert color="red">{error ?? "Song not found."}</Alert>
      </Container>
    );
  }

  return (
    <Container component="main" size="lg" py={{ base: "md", sm: "xl" }}>
      <Stack gap="lg">
        <Button
          variant="subtle"
          leftSection={<IconArrowLeft size={18} />}
          onClick={() => navigate(`/songs/${songId}`)}
          style={{ alignSelf: "flex-start" }}
        >
          Back
        </Button>

        {error && (
          <Alert color="red" title="Something went wrong" withCloseButton
            onClose={() => setError(null)}>
            {error}
          </Alert>
        )}

        <Paper withBorder p="md">
          <Stack gap="sm">
            <TextInput
              label="Song title"
              value={songTitle}
              disabled={savingSong}
              onChange={(event) => setSongTitle(event.currentTarget.value)}
            />
            <TextInput
              label="Shorthand"
              value={songShorthand}
              maxLength={10}
              placeholder="e.g. CHR"
              disabled={savingSong}
              onChange={(event) =>
                setSongShorthand(event.currentTarget.value)
              }
            />
            <Textarea
              label="Notes"
              value={songNotes}
              minRows={3}
              disabled={savingSong}
              onChange={(event) => setSongNotes(event.currentTarget.value)}
            />
            {songDirty && (
              <Group justify="flex-end" gap="xs">
                <ActionIcon
                  variant="light"
                  color="green"
                  size="lg"
                  aria-label="Save song arrangement details"
                  title="Save"
                  loading={savingSong}
                  onClick={saveSong}
                >
                  <IconCheck size={20} />
                </ActionIcon>
                <ActionIcon
                  variant="subtle"
                  size="lg"
                  aria-label="Discard song arrangement details"
                  title="Discard"
                  disabled={savingSong}
                  onClick={discardSong}
                >
                  <IconX size={20} />
                </ActionIcon>
              </Group>
            )}
          </Stack>
        </Paper>

        <Group justify="space-between" align="center" wrap="wrap">
          <Title order={2} size="h4">Sample arrangement</Title>
          <Group gap="sm">
            <Switch
              label="Show Hidden / Redundant"
              checked={showHiddenAndRedundant}
              onChange={(event) =>
                setShowHiddenAndRedundant(event.currentTarget.checked)
              }
            />
            <Text size="sm" c="dimmed">
              Hidden: {hiddenCount} · Redundant: {redundantCount}
            </Text>
          </Group>
        </Group>

        {arrangedSamples.length === 0 ? (
          <Text c="dimmed">No samples in this song.</Text>
        ) : (
          <Stack gap="md" className="song-arrangement-list">
            {arrangedSamples.map((sample) => {
              const activeIndex = displayedActive.findIndex(
                (item) => item.id === sample.id,
              );
              const hiddenOrRedundant = isHiddenSongSample(sample);
              return (
                <ArrangementSample
                  key={sample.id}
                  sample={sample}
                  categories={arrangementCategories}
                  saving={savingSampleId === sample.id}
                  canMoveUp={!hiddenOrRedundant && activeIndex > 0}
                  canMoveDown={
                    !hiddenOrRedundant
                    && activeIndex >= 0
                    && activeIndex < displayedActive.length - 1
                  }
                  onMoveUp={() => moveSample(sample.id, -1)}
                  onMoveDown={() => moveSample(sample.id, 1)}
                  onDuplicate={() => duplicateSample(sample)}
                  onUpdate={updateSample}
                  onTagsChange={updateTags}
                />
              );
            })}
          </Stack>
        )}
      </Stack>
    </Container>
  );
}

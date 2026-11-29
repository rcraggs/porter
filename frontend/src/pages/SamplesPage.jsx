import {
  DndContext,
  PointerSensor,
  TouchSensor,
  pointerWithin,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  ActionIcon,
  Alert,
  Badge,
  Button,
  Center,
  Container,
  Drawer,
  Group,
  Loader,
  Paper,
  Select,
  Stack,
  Switch,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { IconPencil, IconSettings } from "@tabler/icons-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import MetadataSection from "../components/MetadataSection";
import SampleCard from "../components/SampleCard";
import SampleList from "../components/SampleList";
import SampleFilterDrawer from "../components/SampleFilterDrawer";
import { useSampleFilters } from "../context/SampleFilterContext";
import StatusIndicator, { getStatusBackground } from "../components/StatusIndicator";
import SongEditorDrawer from "../components/SongEditorDrawer";
import SongPicker from "../components/SongPicker";
import "../components/SampleCard.css";

export const STATUS_ORDER = {
  Current: 0,
  Recorded: 1,
  Abandoned: 2,
  Finished: 3,
};

const NO_STATUS_ORDER = 4;
const SAMPLE_BPM_OPTIONS = [
  60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160,
].map((value) => ({
  value: String(value),
  label: `${value} BPM`,
}));

export function songStatus(song) {
  return (
    song?.tags?.find(
      (tag) => tag.category === "Song Status"
    )?.name ?? null
  );
}

export default function SamplesPage() {
  const navigate = useNavigate();
  const { filterSamples, activeFilterCount } = useSampleFilters();
  const [samples, setSamples] = useState([]);
  const [tagCategories, setTagCategories] = useState([]);
  const [songs, setSongs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [movingSampleId, setMovingSampleId] = useState(null);
  const [playingSample, setPlayingSample] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [selectedSampleId, setSelectedSampleId] = useState(null);
  const [selectedSongId, setSelectedSongId] = useState(null);
  const [savingSample, setSavingSample] = useState(false);
  const [savingSong, setSavingSong] = useState(false);
  const [controlsOpened, setControlsOpened] = useState(false);
  const [showStatusEmoji, setShowStatusEmoji] = useState(true);
  const [showStatusBackground, setShowStatusBackground] = useState(true);
  const audioRef = useRef(null);

  const selectedSample = samples.find((sample) => sample.id === selectedSampleId) ?? null;
  const selectedSong = samples.find((sample) => sample.song?.id === selectedSongId)?.song ?? null;

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 250, tolerance: 8 } })
  );

  useEffect(() => {
    const controller = new AbortController();
    async function loadPageData() {
      try {
        const [
          samplesResponse,
          categoriesResponse,
          songsResponse,
        ] = await Promise.all([
          fetch("/samples", { signal: controller.signal }),
          fetch("/tag-categories", { signal: controller.signal }),
          fetch("/songs", { signal: controller.signal }),
        ]);
        if (!samplesResponse.ok) throw new Error(`Failed to load samples (${samplesResponse.status})`);
        if (!categoriesResponse.ok) throw new Error(`Failed to load tag categories (${categoriesResponse.status})`);
        if (!songsResponse.ok) throw new Error(`Failed to load songs (${songsResponse.status})`);
        const [samplesData, categoriesData, songsData] = await Promise.all([
          samplesResponse.json(),
          categoriesResponse.json(),
          songsResponse.json(),
        ]);
        setSamples(samplesData);
        setTagCategories(categoriesData);
        setSongs(songsData);
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    loadPageData();
    return () => controller.abort();
  }, []);

  const filteredSamples = useMemo(
    () => filterSamples(samples),
    [filterSamples, samples]
  );

  const groups = useMemo(() => {
    const grouped = new Map();
    for (const sample of filteredSamples) {
      const key = sample.song ? `song:${sample.song.id}` : "unassigned";
      if (!grouped.has(key)) grouped.set(key, { key, song: sample.song, samples: [] });
      grouped.get(key).samples.push(sample);
    }
    return Array.from(grouped.values()).sort((first, second) => {
      if (first.key === "unassigned") return 1;
      if (second.key === "unassigned") return -1;
      const firstStatusOrder = STATUS_ORDER[songStatus(first.song)] ?? NO_STATUS_ORDER;
      const secondStatusOrder = STATUS_ORDER[songStatus(second.song)] ?? NO_STATUS_ORDER;
      const statusDifference = firstStatusOrder - secondStatusOrder;
      if (statusDifference !== 0) return statusDifference;
      return first.song.title.localeCompare(second.song.title);
    });
  }, [filteredSamples]);

  function replaceSong(updatedSong) {
    setSamples((current) => current.map((sample) =>
      sample.song?.id === updatedSong.id
        ? { ...sample, song: updatedSong }
        : sample
    ));

    setSongs((current) => {
      const exists = current.some((song) => song.id === updatedSong.id);

      return exists
        ? current.map((song) =>
            song.id === updatedSong.id ? updatedSong : song
          )
        : [updatedSong, ...current];
    });
  }

  async function updateSong(songId, changes) {
    setSavingSong(true);
    setError(null);
    try {
      const response = await fetch(`/songs/${songId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(changes),
      });
      if (!response.ok) throw new Error(`Failed to update song (${response.status})`);
      const updatedSong = await response.json();
      replaceSong(updatedSong);
      return updatedSong;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSong(false);
    }
  }

  async function updateSongTags(songId, categoryId, tagIds) {
    setSavingSong(true);
    setError(null);
    try {
      const response = await fetch(`/songs/${songId}/tags/${categoryId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tag_ids: tagIds }),
      });
      if (!response.ok) throw new Error(`Failed to update song tags (${response.status})`);
      replaceSong(await response.json());
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSong(false);
    }
  }

  async function updateSample(sampleId, changes) {
    setSavingSample(true);
    setError(null);

    try {
      const response = await fetch(`/samples/${sampleId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(changes),
      });

      if (!response.ok) {
        throw new Error(`Failed to update sample (${response.status})`);
      }

      const updatedSample = await response.json();
      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId
            ? { ...sample, ...updatedSample }
            : sample
        )
      );
      return updatedSample;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function updateSampleTags(sampleId, categoryId, tagIds) {
    if (savingSample) return;
    const previousSamples = samples;
    setSavingSample(true);
    setError(null);
    const category = tagCategories.find((item) => item.id === categoryId);
    setSamples((current) => current.map((sample) => {
      if (sample.id !== sampleId) return sample;
      const categoryIds = new Set(category?.tags.map((tag) => tag.id) ?? []);
      const existing = (sample.tags ?? []).filter((tag) => !categoryIds.has(tag.id));
      const selected = category?.tags.filter((tag) => tagIds.includes(tag.id)).map((tag) => ({
        ...tag,
        category_id: category.id,
        category: category.name,
      })) ?? [];
      return { ...sample, tags: [...existing, ...selected] };
    }));
    try {
      const response = await fetch(`/samples/${sampleId}/tags/${categoryId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tag_ids: tagIds }),
      });
      if (!response.ok) throw new Error(`Failed to update tags (${response.status})`);
    } catch (err) {
      setSamples(previousSamples);
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function assignSampleToSong(sampleId, songId) {
    const response = await fetch(`/samples/${sampleId}/song`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ song_id: songId }),
    });
    if (!response.ok) throw new Error(`Failed to assign sample (${response.status})`);
    return response.json();
  }

  async function moveSampleToSong(sampleId, song) {
    setMovingSampleId(sampleId);
    setError(null);
    try {
      await assignSampleToSong(sampleId, song?.id ?? null);
      setSamples((current) => current.map((sample) =>
        sample.id === sampleId ? { ...sample, song: song ?? null } : sample
      ));
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  async function createSongFromSample(sample) {
    setSavingSample(true);
    setError(null);

    try {
      const response = await fetch(
        `/songs/from-sample/${sample.id}`,
        { method: "POST" }
      );

      if (!response.ok) {
        throw new Error(
          `Failed to create song (${response.status})`
        );
      }

      const result = await response.json();
      setSongs((current) => [result.song, ...current]);
      setSamples((current) =>
        current.map((item) =>
          item.id === sample.id
            ? { ...item, song: result.song }
            : item
        )
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function handleDragEnd(event) {
    const sourceSampleId = Number(event.active.id);
    const target = event.over?.data.current;
    if (!target || sourceSampleId === target.sample?.id) return;
    try {
      if (target.type === "group") {
        await moveSampleToSong(sourceSampleId, target.song);
      } else if (target.type === "sample") {
        if (target.sample.song) {
          await moveSampleToSong(sourceSampleId, target.sample.song);
        } else {
          const response = await fetch("/songs/from-samples", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sample_ids: [sourceSampleId, target.sample.id] }),
          });
          if (!response.ok) throw new Error(`Failed to create group (${response.status})`);
          const result = await response.json();
          setSamples((current) => current.map((sample) =>
            result.sample_ids.includes(sample.id) ? { ...sample, song: result.song } : sample
          ));
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  function handlePlay(sample) {
    const audio = audioRef.current;
    if (!audio) return;
    if (playingSample?.id === sample.id) {
      if (audio.paused) audio.play().catch((err) => setError(`Audio playback failed: ${err.message}`));
      else audio.pause();
      return;
    }
    setPlayingSample(sample);
    setIsPlaying(false);
    audio.src = sample.audio_url;
    audio.load();
    audio.play().catch((err) => setError(`Audio playback failed: ${err.message}`));
  }

  if (loading) {
    return <Center py="xl"><Stack align="center"><Loader /><Text c="dimmed">Loading samples…</Text></Stack></Center>;
  }

  return (
    <>
      <Container component="main" className="samples-page" size="sm" py={{ base: "md", sm: "xl" }}>
        <Stack gap="lg">
          <Group justify="flex-end">
            <ActionIcon
              variant={activeFilterCount > 0 ? "light" : "subtle"}
              size="lg"
              aria-label={
                activeFilterCount > 0
                  ? `Open controls, ${activeFilterCount} active filters`
                  : "Open controls"
              }
              title="Controls"
              onClick={() => setControlsOpened(true)}
            >
              <IconSettings size={20} stroke={1.8} aria-hidden="true" />
            </ActionIcon>
          </Group>

          {error && <Alert color="red" title="Something went wrong" withCloseButton onClose={() => setError(null)}>{error}</Alert>}
          {groups.length === 0 ? (
            <Paper withBorder radius="md" p="xl">
              <Text c="dimmed" ta="center">
                {activeFilterCount > 0
                  ? "No samples match the current filters."
                  : "No samples have been added yet."}
              </Text>
            </Paper>
          ) : (
            <DndContext sensors={sensors} collisionDetection={pointerWithin} onDragEnd={handleDragEnd}>
              <Stack gap="lg">
                {groups.map((group) => (
                  <DroppableGroup
                    key={group.key}
                    group={group}
                    onOpenSong={(songId) => navigate(`/songs/${songId}`)}
                    showStatusEmoji={showStatusEmoji}
                    showStatusBackground={showStatusBackground}
                  >
                    <SampleList
                      samples={group.samples}
                      onPlay={handlePlay}
                      onOpen={(item) => setSelectedSampleId(item.id)}
                      playingSampleId={playingSample?.id ?? null}
                      isPlaying={isPlaying}
                      showStatusEmoji={showStatusEmoji}
                      showStatusBackground={showStatusBackground}
                      renderSample={(sample, card) => (
                        <DraggableSample
                          key={sample.id}
                          sample={sample}
                          disabled={movingSampleId === sample.id}
                        >
                          {card}
                        </DraggableSample>
                      )}
                    />
                  </DroppableGroup>
                ))}
              </Stack>
            </DndContext>
          )}
          <audio ref={audioRef} onPlay={() => setIsPlaying(true)} onPause={() => setIsPlaying(false)} onEnded={() => { setIsPlaying(false); setPlayingSample(null); }} />
        </Stack>
      </Container>

      <SampleEditorDrawer
        sample={selectedSample}
        opened={selectedSample !== null}
        saving={savingSample}
        categories={tagCategories.filter((category) => category.applies_to_samples)}
        songs={songs}
        onClose={() => setSelectedSampleId(null)}
        onUpdate={updateSample}
        onTagsChange={updateSampleTags}
        onAssignSong={(song) =>
          moveSampleToSong(selectedSample.id, song)
        }
        onRemoveSong={() =>
          moveSampleToSong(selectedSample.id, null)
        }
        onCreateSong={() =>
          createSongFromSample(selectedSample)
        }
      />

      <SongEditorDrawer
        song={selectedSong}
        opened={selectedSong !== null}
        categories={tagCategories.filter((category) => category.applies_to_songs)}
        saving={savingSong}
        onClose={() => setSelectedSongId(null)}
        onUpdate={updateSong}
        onTagsChange={updateSongTags}
      />

      <Drawer
        opened={controlsOpened}
        onClose={() => setControlsOpened(false)}
        position="right"
        size="sm"
        title="Controls"
      >
        <Stack gap="xl">
          <Stack gap="sm">
            <Title order={3} size="h5">Filters</Title>
            <SampleFilterDrawer
              opened
              embedded
              onClose={() => {}}
              categories={tagCategories}
              samples={samples}
            />
          </Stack>

          <Stack gap="sm">
            <Title order={3} size="h5">Display</Title>
            <Switch
              label="Show status icons"
              description="Show an icon beside song and sample titles."
              checked={showStatusEmoji}
              onChange={(event) =>
                setShowStatusEmoji(event.currentTarget.checked)
              }
            />
            <Switch
              label="Show status background colours"
              description="Tint song groups and sample cards by status."
              checked={showStatusBackground}
              onChange={(event) =>
                setShowStatusBackground(event.currentTarget.checked)
              }
            />
          </Stack>
        </Stack>
      </Drawer>
    </>
  );
}

function SampleEditorDrawer({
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
    const nextTitle = trimmed && trimmed !== sample.filename
      ? trimmed
      : null;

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
        editingTitle ? (
          <TextInput
            aria-label="Sample title"
            value={title}
            autoFocus
            disabled={saving}
            onChange={(event) => setTitle(event.target.value)}
            onBlur={saveTitle}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.currentTarget.blur();
              }
              if (event.key === "Escape") {
                setTitle(displayTitle);
                setEditingTitle(false);
              }
            }}
          />
        ) : (
          <Group gap="xs" wrap="nowrap">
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
        )
      }
    >
      <Stack gap="lg">
        {sample.title && (
          <Text size="xs" c="dimmed">
            File: {sample.filename}
          </Text>
        )}

        <Stack gap="xs">
          <Select
            label="BPM"
            description={
              sample.bpm != null
                ? `Current stored BPM: ${sample.bpm}`
                : "No BPM is currently stored"
            }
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

          <Text size="sm" c="dimmed">
            Time signature: {sample.time_signature ?? "Unknown"}
          </Text>
        </Stack>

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

function DroppableGroup({
  group,
  children,
  onOpenSong,
  showStatusEmoji,
  showStatusBackground,
}) {
  const { isOver, setNodeRef } = useDroppable({
    id: group.key,
    data: { type: "group", song: group.song },
  });
  return (
    <Paper
      ref={setNodeRef}
      component="section"
      className={`sample-group ${isOver ? "drop-target" : ""}`}
      withBorder
      radius="lg"
      p={{ base: "sm", sm: "md" }}
      shadow="xs"
      style={{
        backgroundColor: getStatusBackground(
          songStatus(group.song),
          showStatusBackground
        ),
      }}
    >
      <Stack gap="sm">
        <Group justify="space-between" wrap="nowrap">
          {group.song ? (
            <Group gap="xs" wrap="nowrap" style={{ flex: 1, minWidth: 0 }}>
              <StatusIndicator
                status={songStatus(group.song)}
                showEmoji={showStatusEmoji}
              />
              <Title
              order={2}
              size="h4"
              role="button"
              tabIndex={0}
              style={{ cursor: "pointer", flex: 1, minWidth: 0 }}
              onPointerDown={(event) => event.stopPropagation()}
              onClick={() => onOpenSong(group.song.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") onOpenSong(group.song.id);
              }}
              >
                {group.song.title}
              </Title>
            </Group>
          ) : <Title order={2} size="h4">Unassigned</Title>}
          <Badge variant="light" color={group.song ? "blue" : "gray"} circle size="lg">{group.samples.length}</Badge>
        </Group>
        <Stack gap="xs">{children}</Stack>
      </Stack>
    </Paper>
  );
}

function DraggableSample({ sample, disabled, children }) {
  const { attributes, listeners, setNodeRef: setDraggableRef, transform, isDragging } = useDraggable({ id: sample.id, disabled });
  const { isOver, setNodeRef: setDroppableRef } = useDroppable({ id: `sample:${sample.id}`, data: { type: "sample", sample } });
  function setNodeRef(node) { setDraggableRef(node); setDroppableRef(node); }
  const style = transform ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` } : undefined;
  const className = ["sample-wrapper", isDragging ? "sample-dragging" : "", isOver ? "sample-drop-target" : ""].filter(Boolean).join(" ");
  return <div ref={setNodeRef} style={style} className={className} aria-disabled={disabled} {...listeners} {...attributes}>{children}</div>;
}

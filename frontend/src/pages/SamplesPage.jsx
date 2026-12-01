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
  Stack,
  Switch,
  Text,
  Title,
} from "@mantine/core";
import { IconSettings } from "@tabler/icons-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import MetadataSection from "../components/MetadataSection";
import SampleCard from "../components/SampleCard";
import SampleList from "../components/SampleList";
import SampleFilterDrawer from "../components/SampleFilterDrawer";
import SampleEditorDrawer from "../components/SampleEditorDrawer";
import { useSampleFilters } from "../context/SampleFilterContext";
import StatusIndicator, { getStatusBackground } from "../components/StatusIndicator";
import SongEditorDrawer from "../components/SongEditorDrawer";
import SongPicker from "../components/SongPicker";
import "../components/SampleCard.css";

export const STATUS_ORDER = {
  Current: 0,
  Finished: 4,
  Recorded: 5,
  Abandoned: 6,
};

const NO_STATUS_ORDER = 1;
const INBOX_ORDER = 2;
const UNASSIGNED_ORDER = 3;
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
  const [stopPreviewPlaybackToken, setStopPreviewPlaybackToken] = useState(0);
  const [selectedSampleId, setSelectedSampleId] = useState(null);
  const [selectedSongId, setSelectedSongId] = useState(null);
  const [savingSample, setSavingSample] = useState(false);
  const [savingSong, setSavingSong] = useState(false);
  const [controlsOpened, setControlsOpened] = useState(false);
  const [showStatusEmoji, setShowStatusEmoji] = useState(true);
  const [showStatusBackground, setShowStatusBackground] = useState(true);
  const [ingestRunning, setIngestRunning] = useState(false);
  const [ingestMessage, setIngestMessage] = useState(null);
  const ingestFinishedRef = useRef(false);
  const audioRef = useRef(null);
  const previewEndRef = useRef(null);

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

  async function refreshSamplesAndSongs() {
    const [samplesResponse, songsResponse] = await Promise.all([
      fetch("/samples"),
      fetch("/songs"),
    ]);
    if (!samplesResponse.ok) throw new Error(`Failed to refresh samples (${samplesResponse.status})`);
    if (!songsResponse.ok) throw new Error(`Failed to refresh songs (${songsResponse.status})`);
    const [samplesData, songsData] = await Promise.all([
      samplesResponse.json(),
      songsResponse.json(),
    ]);
    setSamples(samplesData);
    setSongs(songsData);
  }

  function ingestSuccessMessage(status) {
    const created = status.samples_created ?? status.new_samples ?? 0;
    const existing = status.existing_samples ?? status.samples_existing ?? 0;
    return `Ingest completed: ${created} new sample${created === 1 ? "" : "s"}, ${existing} existing.`;
  }

  async function checkIngestStatus(signal) {
    const response = await fetch("/ingest/status", { signal });
    if (!response.ok) throw new Error(`Failed to check ingest status (${response.status})`);
    const status = await response.json();
    if (status.status === "running") {
      ingestFinishedRef.current = false;
      setIngestRunning(true);
      return;
    }
    setIngestRunning(false);
    if (status.status === "completed" && !ingestFinishedRef.current) {
      ingestFinishedRef.current = true;
      await refreshSamplesAndSongs();
      setIngestMessage(ingestSuccessMessage(status));
    } else if (status.status === "failed") {
      ingestFinishedRef.current = true;
      setError(status.error ?? status.message ?? "Ingest failed");
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    checkIngestStatus(controller.signal).catch((err) => {
      if (err.name !== "AbortError") setError(err.message);
    });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!ingestRunning) return undefined;
    const controller = new AbortController();
    const intervalId = window.setInterval(() => {
      checkIngestStatus(controller.signal).catch((err) => {
        if (err.name !== "AbortError") {
          setIngestRunning(false);
          setError(err.message);
        }
      });
    }, 1000);
    return () => {
      controller.abort();
      window.clearInterval(intervalId);
    };
  }, [ingestRunning]);

  async function startIngest() {
    setError(null);
    setIngestMessage(null);
    ingestFinishedRef.current = false;
    try {
      const response = await fetch("/ingest", { method: "POST" });
      if (response.status === 409) {
        setIngestRunning(true);
        return;
      }
      if (!response.ok) {
        let detail = `Failed to start ingest (${response.status})`;
        try {
          const body = await response.json();
          detail = body.detail ?? body.error ?? body.message ?? detail;
        } catch {
          // Use the HTTP status message when there is no JSON response body.
        }
        throw new Error(detail);
      }
      setIngestRunning(true);
    } catch (err) {
      setIngestRunning(false);
      setError(err.message);
    }
  }

  const filteredSamples = useMemo(
    () => filterSamples(samples),
    [filterSamples, samples]
  );

  const groups = useMemo(() => {
    const grouped = new Map();
    for (const sample of filteredSamples) {
      const key = sample.song
        ? `song:${sample.song.id}`
        : sample.triaged_at
          ? "unassigned"
          : "inbox";
      if (!grouped.has(key)) grouped.set(key, { key, song: sample.song, samples: [] });
      grouped.get(key).samples.push(sample);
    }
    return Array.from(grouped.values()).sort((first, second) => {
      const firstOrder = first.key === "inbox"
        ? INBOX_ORDER
        : first.key === "unassigned"
          ? UNASSIGNED_ORDER
          : STATUS_ORDER[songStatus(first.song)] ?? NO_STATUS_ORDER;

      const secondOrder = second.key === "inbox"
        ? INBOX_ORDER
        : second.key === "unassigned"
          ? UNASSIGNED_ORDER
          : STATUS_ORDER[songStatus(second.song)] ?? NO_STATUS_ORDER;

      const orderDifference = firstOrder - secondOrder;
      if (orderDifference !== 0) return orderDifference;

      if (["inbox", "unassigned"].includes(first.key) || ["inbox", "unassigned"].includes(second.key)) {
        return 0;
      }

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

  async function duplicateSample(sample) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await fetch(`/samples/${sample.id}/duplicate`, {
        method: "POST",
      });
      if (!response.ok) {
        throw new Error(`Failed to duplicate sample (${response.status})`);
      }
      const duplicate = await response.json();
      setSamples((current) => [duplicate, ...current]);
      setSelectedSampleId(duplicate.id);
      return duplicate;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function deleteSample(sample) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await fetch(`/samples/${sample.id}`, {
        method: "DELETE",
      });
      if (!response.ok) {
        throw new Error(`Failed to delete sample (${response.status})`);
      }
      setSamples((current) =>
        current.filter((item) => item.id !== sample.id)
      );
      setSelectedSampleId(null);
      if (playingSample?.id === sample.id) {
        audioRef.current?.pause();
        setPlayingSample(null);
        setIsPlaying(false);
      }
      return response.json();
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
      const result = await assignSampleToSong(sampleId, song?.id ?? null);
      setSamples((current) => current.map((sample) =>
        sample.id === sampleId
          ? { ...sample, song: song ?? null, triaged_at: result.triaged_at }
          : sample
      ));
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  async function setSampleTriage(sampleId, destination) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await fetch(`/samples/${sampleId}/triage/${destination}`, { method: "POST" });
      if (!response.ok) throw new Error(`Failed to move sample to ${destination} (${response.status})`);
      const updatedSample = await response.json();
      setSamples((current) => current.map((sample) =>
        sample.id === sampleId ? updatedSample : sample
      ));
      return updatedSample;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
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
            ? { ...item, song: result.song, triaged_at: item.triaged_at ?? new Date().toISOString() }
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
        if (target.groupKey === "inbox") {
          await setSampleTriage(sourceSampleId, "inbox");
        } else if (target.groupKey === "unassigned") {
          await setSampleTriage(sourceSampleId, "unassigned");
        } else {
          await moveSampleToSong(sourceSampleId, target.song);
        }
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
            result.sample_ids.includes(sample.id) ? { ...sample, song: result.song, triaged_at: sample.triaged_at ?? new Date().toISOString() } : sample
          ));
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  function stopPagePlayback() {
    const audio = audioRef.current;
    if (audio && !audio.paused) {
      audio.pause();
    }
    setIsPlaying(false);
    setPlayingSample(null);
  }

  function handlePreviewPlaybackStart() {
    stopPagePlayback();
  }

  function handlePlay(sample) {
    setStopPreviewPlaybackToken((current) => current + 1);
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
    const previewStart = sample.preview_start_seconds
      ?? sample.music_start_seconds
      ?? 0;
    previewEndRef.current = sample.preview_end_seconds
      ?? sample.duration_seconds
      ?? null;
    audio.currentTime = previewStart;
    audio.play().catch((err) => setError(`Audio playback failed: ${err.message}`));
  }

  function scrollToGroup(groupKey) {
    document.getElementById(`sample-group-${groupKey}`)?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  if (loading) {
    return <Center py="xl"><Stack align="center"><Loader /><Text c="dimmed">Loading samples…</Text></Stack></Center>;
  }

  return (
    <>
      <Container component="main" className="samples-page" size="sm" py={{ base: "md", sm: "xl" }}>
        <Stack gap="lg">
          <Group justify="space-between">
            <Group gap="xs">
              <Button
                variant="subtle"
                size="compact-sm"
                onClick={() => scrollToGroup("inbox")}
              >
                Inbox
              </Button>

              <Button
                variant="subtle"
                size="compact-sm"
                onClick={() => scrollToGroup("unassigned")}
              >
                Unassigned
              </Button>
            </Group>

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
          {ingestMessage && (
            <Alert color="green" title="Ingest complete" withCloseButton onClose={() => setIngestMessage(null)}>
              {ingestMessage}
            </Alert>
          )}
          {groups.length === 0 ? (
            <Paper withBorder radius={0} p="xl">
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
          <audio ref={audioRef} onPlay={() => setIsPlaying(true)} onPause={() => setIsPlaying(false)} onTimeUpdate={(event) => {
              const end = previewEndRef.current;
              if (end != null && event.currentTarget.currentTime >= end) {
                event.currentTarget.pause();
                setIsPlaying(false);
                setPlayingSample(null);
              }
            }} onEnded={() => { setIsPlaying(false); setPlayingSample(null); }} />
        </Stack>
      </Container>

      <SampleEditorDrawer
        sample={selectedSample}
        opened={selectedSample !== null}
        saving={savingSample}
          onPreviewPlaybackStart={handlePreviewPlaybackStart}
          stopPreviewPlaybackToken={stopPreviewPlaybackToken}
        categories={tagCategories.filter((category) => category.applies_to_samples)}
        songs={songs}
        onClose={() => {
          setStopPreviewPlaybackToken((current) => current + 1);
          setSelectedSampleId(null);
        }}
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
        onLeaveUnassigned={() =>
          setSampleTriage(selectedSample.id, "unassigned")
        }
        onDuplicate={duplicateSample}
        onDelete={deleteSample}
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
          <Stack gap="sm">
            <Title order={3} size="h5">Ingest</Title>

            <Button
              onClick={startIngest}
              disabled={ingestRunning}
              leftSection={ingestRunning ? <Loader size="xs" /> : undefined}
            >
              {ingestRunning ? "Ingesting…" : "Ingest"}
            </Button>
          </Stack>

          <Stack gap="sm">
            <Title order={3} size="h5">Administration</Title>
            <Button
              variant="light"
              onClick={() => {
                setControlsOpened(false);
                navigate("/tags");
              }}
            >
              Manage tags
            </Button>
          </Stack>

        </Stack>
      </Drawer>
    </>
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
    data: { type: "group", song: group.song, groupKey: group.key },
  });
  return (
    <Paper
      ref={setNodeRef}
      id={`sample-group-${group.key}`}
      component="section"
      className={`sample-group ${isOver ? "drop-target" : ""}`}
      withBorder
      radius={0}
      p={{ base: "sm", sm: "md" }}
      shadow="xs"
      style={{
        backgroundColor: showStatusBackground
          ? songStatus(group.song)
            ? getStatusBackground(songStatus(group.song), true)
            : "var(--mantine-color-grape-0)"
          : undefined,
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
          ) : <Title order={2} size="h4">{group.key === "inbox" ? "Inbox" : "Unassigned"}</Title>}
          <Badge
              variant="light"
              color={group.song ? "blue" : "gray"}
              radius={0}
              size="md"
            >
              {group.samples.length}
            </Badge>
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

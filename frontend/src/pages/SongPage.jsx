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
  Title,
} from "@mantine/core";
import { IconArrowLeft, IconPencil, IconSettings } from "@tabler/icons-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import SampleFilterDrawer from "../components/SampleFilterDrawer";
import SampleEditorDrawer from "../components/SampleEditorDrawer";
import SampleList from "../components/SampleList";
import StatusIndicator from "../components/StatusIndicator";
import SongEditorDrawer from "../components/SongEditorDrawer";
import { useSampleFilters } from "../context/SampleFilterContext";

function songStatus(song) {
  return (
    song?.tags?.find(
      (tag) => tag.category === "Song Status"
    )?.name ?? null
  );
}

export default function SongPage() {
  const { songId } = useParams();
  const navigate = useNavigate();
  const {
    activeFilterCount,
    filterSamples,
    filterSongSamples,
  } = useSampleFilters();

  const [song, setSong] = useState(null);
  const [samples, setSamples] = useState([]);
  const [candidateSamples, setCandidateSamples] = useState([]);
  const [songs, setSongs] = useState([]);
  const [selectedSampleId, setSelectedSampleId] = useState(null);
  const [savingSample, setSavingSample] = useState(false);
  const [requestedPurpose, setRequestedPurpose] = useState(null);
  const [tagCategories, setTagCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState(null);
  const [playingSample, setPlayingSample] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [stopPreviewPlaybackToken, setStopPreviewPlaybackToken] = useState(0);
  const [controlsOpened, setControlsOpened] = useState(false);
  const [songEditorOpened, setSongEditorOpened] = useState(false);
  const [savingSong, setSavingSong] = useState(false);
  const [addingSampleIds, setAddingSampleIds] = useState(() => new Set());
  const [showStatusIcons, setShowStatusIcons] = useState(true);
  const [showStatusBackground, setShowStatusBackground] = useState(true);
  const audioRef = useRef(null);
  const previewEndRef = useRef(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadPageData() {
      setLoading(true);
      setNotFound(false);
      setError(null);

      try {
        const [
          songResponse,
          candidatesResponse,
          categoriesResponse,
          songsResponse,
        ] = await Promise.all([
          fetch(`/songs/${songId}`, { signal: controller.signal }),
          fetch(
            `/songs/${songId}/candidates${
              requestedPurpose
                ? `?purpose=${encodeURIComponent(requestedPurpose)}`
                : ""
            }`,
            { signal: controller.signal }
          ),
          fetch("/tag-categories", { signal: controller.signal }),
          fetch("/songs", { signal: controller.signal }),
        ]);

        if (songResponse.status === 404) {
          setNotFound(true);
          return;
        }

        if (!songResponse.ok) {
          throw new Error(
            `Failed to load song (${songResponse.status})`
          );
        }

        if (!candidatesResponse.ok) {
          throw new Error(
            `Failed to load candidate samples (${candidatesResponse.status})`
          );
        }

        if (!categoriesResponse.ok) {
          throw new Error(
            `Failed to load tag categories (${categoriesResponse.status})`
          );
        }

        if (!songsResponse.ok) {
          throw new Error(
            `Failed to load songs (${songsResponse.status})`
          );
        }

        const [
          songData,
          candidatesData,
          categoriesData,
          songsData,
        ] = await Promise.all([
          songResponse.json(),
          candidatesResponse.json(),
          categoriesResponse.json(),
          songsResponse.json(),
        ]);

        setSong(songData.song);
        setSamples(songData.samples);
        setCandidateSamples(candidatesData.samples);
        setTagCategories(categoriesData);
        setSongs(songsData);
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err.message);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadPageData();
    return () => controller.abort();
  }, [songId, requestedPurpose]);

  const visibleSongSamples = useMemo(
    () => (
      filterSongSamples
        ? filterSamples(samples)
        : samples
    ),
    [filterSamples, filterSongSamples, samples]
  );

  const visibleCandidateSamples = useMemo(
    () => filterSamples(candidateSamples),
    [candidateSamples, filterSamples]
  );

  const allVisibleSamples = useMemo(
    () => [...samples, ...candidateSamples],
    [candidateSamples, samples]
  );

  const selectedSample = allVisibleSamples.find(
    (sample) => sample.id === selectedSampleId
  ) ?? null;

  const purposeOptions = useMemo(() => {
    const purposeCategory = tagCategories.find(
      (category) => category.name === "Purpose"
    );

    return [
      { value: "", label: "Anything" },
      ...(purposeCategory?.tags ?? []).map((tag) => ({
        value: tag.name,
        label: tag.name,
      })),
    ];
  }, [tagCategories]);

  function replaceSample(updatedSample) {
    setSamples((current) => current.map((sample) =>
      sample.id === updatedSample.id
        ? { ...sample, ...updatedSample }
        : sample
    ));
    setCandidateSamples((current) => current.map((sample) =>
      sample.id === updatedSample.id
        ? { ...sample, ...updatedSample }
        : sample
    ));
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
      replaceSample(updatedSample);
      return updatedSample;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function refreshSongSamplesAndCandidates() {
    const [songResponse, candidatesResponse] = await Promise.all([
      fetch(`/songs/${songId}`),
      fetch(
        `/songs/${songId}/candidates${
          requestedPurpose
            ? `?purpose=${encodeURIComponent(requestedPurpose)}`
            : ""
        }`
      ),
    ]);
    if (!songResponse.ok || !candidatesResponse.ok) {
      throw new Error("Failed to refresh samples");
    }
    const [songData, candidatesData] = await Promise.all([
      songResponse.json(),
      candidatesResponse.json(),
    ]);
    setSong(songData.song);
    setSamples(songData.samples);
    setCandidateSamples(candidatesData.samples);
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
      await refreshSongSamplesAndCandidates();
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
      setSelectedSampleId(null);
      if (playingSample?.id === sample.id) {
        audioRef.current?.pause();
        setPlayingSample(null);
        setIsPlaying(false);
      }
      await refreshSongSamplesAndCandidates();
      return response.json();
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function updateSampleTags(sampleId, categoryId, tagIds) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await fetch(
        `/samples/${sampleId}/tags/${categoryId}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tag_ids: tagIds }),
        }
      );
      if (!response.ok) {
        throw new Error(`Failed to update sample tags (${response.status})`);
      }
      await refreshSongSamplesAndCandidates();
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function moveSampleToSong(sampleId, targetSong) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await fetch(`/samples/${sampleId}/song`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ song_id: targetSong?.id ?? null }),
      });
      if (!response.ok) {
        throw new Error(`Failed to assign sample (${response.status})`);
      }
      await refreshSongSamplesAndCandidates();
      setSelectedSampleId(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function createSongFromSample(sample) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await fetch(`/songs/from-sample/${sample.id}`, {
        method: "POST",
      });
      if (!response.ok) {
        throw new Error(`Failed to create song (${response.status})`);
      }
      const result = await response.json();
      setSongs((current) => [result.song, ...current]);
      await refreshSongSamplesAndCandidates();
      setSelectedSampleId(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function updateSong(songIdToUpdate, changes) {
    setSavingSong(true);
    setError(null);

    try {
      const response = await fetch(`/songs/${songIdToUpdate}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(changes),
      });

      if (!response.ok) {
        throw new Error(`Failed to update song (${response.status})`);
      }

      const updatedSong = await response.json();
      setSong(updatedSong);
      return updatedSong;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSong(false);
    }
  }

  async function updateSongTags(songIdToUpdate, categoryId, tagIds) {
    setSavingSong(true);
    setError(null);

    try {
      const response = await fetch(
        `/songs/${songIdToUpdate}/tags/${categoryId}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tag_ids: tagIds }),
        }
      );

      if (!response.ok) {
        throw new Error(`Failed to update song tags (${response.status})`);
      }

      setSong(await response.json());
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSong(false);
    }
  }

  async function reloadCandidates() {
    const response = await fetch(
      `/songs/${songId}/candidates${
        requestedPurpose
          ? `?purpose=${encodeURIComponent(requestedPurpose)}`
          : ""
      }`
    );

    if (!response.ok) {
      throw new Error(
        `Failed to reload candidate samples (${response.status})`
      );
    }

    const data = await response.json();
    setCandidateSamples(data.samples);
  }

  async function addSampleToSong(sample) {
    if (addingSampleIds.has(sample.id)) {
      return;
    }

    setAddingSampleIds((current) => {
      const next = new Set(current);
      next.add(sample.id);
      return next;
    });
    setError(null);

    try {
      const response = await fetch(`/samples/${sample.id}/song`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ song_id: song.id }),
      });

      if (!response.ok) {
        throw new Error(`Failed to add sample (${response.status})`);
      }

      setSamples((current) => [
        { ...sample, song },
        ...current.filter((item) => item.id !== sample.id),
      ]);

      setCandidateSamples((current) =>
        current.filter((item) => item.id !== sample.id)
      );

      await reloadCandidates();
    } catch (err) {
      setError(err.message);
    } finally {
      setAddingSampleIds((current) => {
        const next = new Set(current);
        next.delete(sample.id);
        return next;
      });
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
      if (audio.paused) {
        audio.play().catch((err) =>
          setError(`Audio playback failed: ${err.message}`)
        );
      } else {
        audio.pause();
      }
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
    audio.play().catch((err) =>
      setError(`Audio playback failed: ${err.message}`)
    );
  }

  if (loading) {
    return (
      <Center py="xl">
        <Stack align="center">
          <Loader />
          <Text c="dimmed">Loading song…</Text>
        </Stack>
      </Center>
    );
  }

  if (notFound) {
    return (
      <Container size="sm" py="xl">
        <Stack>
          <Button
            variant="subtle"
            leftSection={<IconArrowLeft size={18} stroke={1.8} />}
            onClick={() => navigate(-1)}
          >
            Back
          </Button>
          <Alert color="red" title="Song not found">
            Song {songId} does not exist.
          </Alert>
        </Stack>
      </Container>
    );
  }

  if (!song) {
    return (
      <Container size="sm" py="xl">
        <Alert color="red" title="Unable to load song">
          {error ?? "No song data was returned."}
        </Alert>
      </Container>
    );
  }

  return (
    <>
      <Container
        component="main"
        size="sm"
        py={{ base: "md", sm: "xl" }}
      >
        <Stack gap="lg">
          <Group justify="space-between" align="center">
            <Button
              variant="subtle"
              leftSection={<IconArrowLeft size={18} stroke={1.8} />}
              onClick={() => navigate(-1)}
            >
              Back
            </Button>

            <Group gap="xs">
              <Badge variant="light">
                {visibleSongSamples.length} {visibleSongSamples.length === 1 ? "sample" : "samples"}
              </Badge>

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
          </Group>

          {error && (
            <Alert
              color="red"
              title="Something went wrong"
              withCloseButton
              onClose={() => setError(null)}
            >
              {error}
            </Alert>
          )}

          <Paper withBorder radius={0} p={{ base: "sm", sm: "md" }}>
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <StatusIndicator
                  status={songStatus(song)}
                  showEmoji={showStatusIcons}
                />
                <Title order={1} size="h2">
                  {song.title}
                </Title>
                <ActionIcon
                  variant="subtle"
                  aria-label="Edit song"
                  title="Edit song"
                  onClick={() => setSongEditorOpened(true)}
                >
                  <IconPencil size={20} stroke={1.8} aria-hidden="true" />
                </ActionIcon>
              </Group>

              <Group gap="xs">
                <Text size="sm" c="dimmed">
                  {song.bpm != null
                    ? `${Math.round(song.bpm)} BPM`
                    : "No song BPM"}
                </Text>

                {song.created_at && (
                  <>
                    <Text size="sm" c="dimmed">•</Text>
                    <Text size="sm" c="dimmed">
                      {new Intl.DateTimeFormat(undefined, {
                        dateStyle: "medium",
                      }).format(new Date(song.created_at))}
                    </Text>
                  </>
                )}
              </Group>

              {song.notes && <Text>{song.notes}</Text>}
            </Stack>
          </Paper>

          <Stack gap="xs">
            <Title order={2} size="h4">
              Samples in this song
            </Title>

            <SampleList
              samples={visibleSongSamples}
              onPlay={handlePlay}
              onOpen={(sample) => setSelectedSampleId(sample.id)}
              playingSampleId={playingSample?.id ?? null}
              isPlaying={isPlaying}
              showStatusEmoji={showStatusIcons}
              showStatusBackground={showStatusBackground}
              emptyMessage={
                filterSongSamples && activeFilterCount > 0
                  ? "No samples in this song match the current filters."
                  : "This song has no samples yet."
              }
            />
          </Stack>

          <Stack gap="xs">
            <Group justify="space-between" align="center">
              <Title order={2} size="h4">
                Candidate samples
              </Title>
              <Badge variant="light">
                {visibleCandidateSamples.length}
              </Badge>
            </Group>

            <Select
              label="Looking for:"
              data={purposeOptions}
              value={requestedPurpose ?? ""}
              onChange={(value) =>
                setRequestedPurpose(value || null)
              }
              allowDeselect={false}
              searchable
              clearable={false}
            />

            <SampleList
              samples={visibleCandidateSamples}
              onPlay={handlePlay}
              onOpen={(sample) => setSelectedSampleId(sample.id)}
              playingSampleId={playingSample?.id ?? null}
              isPlaying={isPlaying}
              showStatusEmoji={showStatusIcons}
              showStatusBackground={showStatusBackground}
              showRecommendationInfo
                            onAddToSong={addSampleToSong}
              addingSampleIds={addingSampleIds}
              emptyMessage={
                activeFilterCount > 0
                  ? "No candidate samples match the current filters."
                  : "No candidate samples are available."
              }
            />
          </Stack>

          <audio
            ref={audioRef}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)} onTimeUpdate={(event) => {
              const end = previewEndRef.current;
              if (end != null && event.currentTarget.currentTime >= end) {
                event.currentTarget.pause();
                setIsPlaying(false);
                setPlayingSample(null);
              }
            }}
            onEnded={() => {
              setIsPlaying(false);
              setPlayingSample(null);
            }}
          />
        </Stack>
      </Container>

      <SampleEditorDrawer
        sample={selectedSample}
        opened={selectedSample !== null}
        saving={savingSample}
          onPreviewPlaybackStart={handlePreviewPlaybackStart}
          stopPreviewPlaybackToken={stopPreviewPlaybackToken}
        categories={tagCategories.filter(
          (category) => category.applies_to_samples
        )}
        songs={songs}
        onClose={() => {
          setStopPreviewPlaybackToken((current) => current + 1);
          setSelectedSampleId(null);
        }}
        onUpdate={updateSample}
        onTagsChange={updateSampleTags}
        onAssignSong={(targetSong) =>
          moveSampleToSong(selectedSample.id, targetSong)
        }
        onRemoveSong={() =>
          moveSampleToSong(selectedSample.id, null)
        }
        onCreateSong={() => createSongFromSample(selectedSample)}
        onDuplicate={duplicateSample}
        onDelete={deleteSample}
      />

      <SongEditorDrawer
        song={song}
        opened={songEditorOpened}
        categories={tagCategories.filter(
          (category) => category.applies_to_songs
        )}
        saving={savingSong}
        onClose={() => setSongEditorOpened(false)}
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
            <Title order={3} size="h5">
              Filters
            </Title>

            <SampleFilterDrawer
              opened
              embedded
              onClose={() => {}}
              categories={tagCategories}
              samples={candidateSamples}
              showSongSampleToggle
            />
          </Stack>

          <Stack gap="sm">
            <Title order={3} size="h5">
              Display
            </Title>

            <Switch
              label="Show status icons"
              checked={showStatusIcons}
              onChange={(event) =>
                setShowStatusIcons(event.currentTarget.checked)
              }
            />

            <Switch
              label="Show status background colours"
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

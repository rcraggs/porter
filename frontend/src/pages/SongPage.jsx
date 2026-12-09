import {
  Accordion,
  ActionIcon,
  Alert,
  Badge,
  Button,
  Center,
  Container,
  Drawer,
  Group,
  Loader,
  Modal,
  Paper,
  Select,
  Stack,
  Switch,
  Text,
  Title,
} from "@mantine/core";
import { IconArrowLeft, IconPencil, IconSettings, IconArrowDown, IconReorder } from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import SampleFilterDrawer from "../components/SampleFilterDrawer";
import SampleEditorDrawer from "../components/SampleEditorDrawer";
import SampleList from "../components/SampleList";
import StatusIndicator from "../components/StatusIndicator";
import SongEditorDrawer from "../components/SongEditorDrawer";
import { useSampleFilters } from "../context/SampleFilterContext";
import { useAudioSync } from "../context/AudioSyncContext";
import { useSamplePlayer } from "../audio/useSamplePlayer";
import { useServerStatus } from "../context/ServerStatusContext";
import { libraryRepository } from "../data/libraryRepository";
import { samplesRepository } from "../data/samplesRepository";
import { songsRepository } from "../data/songsRepository";
import TagSummary from "../components/TagSummary";
import { samplesNeedSongMetadata } from "../utils/songMetadata";
import { reanalyseSampleOnClose } from "../utils/sampleReview";
import { splitVisibleSongSamples } from "../utils/sampleStatus";
import {
  readPrependSongShorthand,
  savePrependSongShorthand,
} from "../utils/songShorthand";


function songStatus(song) {
  return song?.status ?? null;
}

export default function SongPage() {
  const { songId } = useParams();
  const navigate = useNavigate();
  const {
    activeFilterCount,
    filterSamples,
    filterSongSamples,
  } = useSampleFilters();
  const { serverAvailable } = useServerStatus();
  const { audioAvailable, ensureAudioAvailable } = useAudioSync();

  const [song, setSong] = useState(null);
  const [samples, setSamples] = useState([]);
  const [candidateSamples, setCandidateSamples] = useState([]);
  const [possibleMatchSamples, setPossibleMatchSamples] = useState([]);
  const [possibleMatchesOpened, setPossibleMatchesOpened] = useState(false);
  const [suggestionsOpened, setSuggestionsOpened] = useState(false);
  const [matchTimeSignature, setMatchTimeSignature] = useState(true);
  const [songs, setSongs] = useState([]);
  const [selectedSampleId, setSelectedSampleId] = useState(null);
  const [savingSample, setSavingSample] = useState(false);
  const [requestedPurpose, setRequestedPurpose] = useState(null);
  const [tagCategories, setTagCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState(null);
  const [stopPreviewPlaybackToken, setStopPreviewPlaybackToken] = useState(0);
  const player = useSamplePlayer();
  const [controlsOpened, setControlsOpened] = useState(false);
  const [songEditorOpened, setSongEditorOpened] = useState(false);
  const [savingSong, setSavingSong] = useState(false);
  const [inheritMetadataOpen, setInheritMetadataOpen] = useState(false);
  const [addingSampleIds, setAddingSampleIds] = useState(() => new Set());
  const [showStatusIcons, setShowStatusIcons] = useState(true);
  const [showStatusBackground, setShowStatusBackground] = useState(true);
  const [prependSongShorthand, setPrependSongShorthand] = useState(
    readPrependSongShorthand,
  );

  useEffect(() => {
    if (!serverAvailable) {
      setSelectedSampleId(null);
      setSongEditorOpened(false);
    }
  }, [serverAvailable]);

  useEffect(() => {
    const controller = new AbortController();
    async function loadPageData() {
      setLoading(true);
      setNotFound(false);
      setError(null);
      try {
        const data = await libraryRepository.loadSong(songId, {
          purpose: requestedPurpose,
          signal: controller.signal,
        });
        setSong(data.song);
        setSamples(data.samples);
        setCandidateSamples([]);
        setPossibleMatchSamples(data.possibleMatchSamples ?? []);
        setTagCategories(data.tagCategories);
        setSongs(data.songs);
      } catch (err) {
        if (err.name !== "AbortError") {
          if (err.status === 404) setNotFound(true);
          else setError(err.message);
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    loadPageData();
    return () => controller.abort();
  }, [songId]);

  const visibleSongSamples = useMemo(
    () => (
      filterSongSamples
        ? filterSamples(samples)
        : samples
    ),
    [filterSamples, filterSongSamples, samples]
  );
  const { visible: activeSongSamples, hidden: hiddenSongSamples } = useMemo(
    () => splitVisibleSongSamples(visibleSongSamples),
    [visibleSongSamples],
  );

  const canApplySongMetadata = useMemo(
    () => samplesNeedSongMetadata(song, samples),
    [samples, song],
  );

  const visibleCandidateSamples = useMemo(
    () => filterSamples(candidateSamples),
    [candidateSamples, filterSamples]
  );

  const allVisibleSamples = useMemo(
    () => [...samples, ...candidateSamples, ...possibleMatchSamples],
    [candidateSamples, possibleMatchSamples, samples]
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
    setPossibleMatchSamples((current) => current.map((sample) =>
      sample.id === updatedSample.id
        ? { ...sample, ...updatedSample }
        : sample
    ));
  }

  async function updateSample(sampleId, changes) {
    setSavingSample(true);
    setError(null);
    try {
      const updatedSample = await samplesRepository.update(sampleId, changes);
      replaceSample(updatedSample);
      return updatedSample;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function reviewSample(sampleId) {
    setSavingSample(true);
    setError(null);
    try {
      const updatedSample = await samplesRepository.review(sampleId);
      replaceSample(updatedSample);
      return updatedSample;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function reanalyseSample(sampleId) {
    setSavingSample(true);
    setError(null);
    try {
      const response = await samplesRepository.reanalyse(sampleId);
      replaceSample(response.sample);
      return response;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSample(false);
    }
  }

  async function leaveSampleUnassigned(sampleId) {
    setSavingSample(true);
    setError(null);
    try {
      const updated = await samplesRepository.leaveUnassigned(sampleId);
      replaceSample(updated);
      return updated;
    } catch (error) {
      setError(error.message);
      throw error;
    } finally {
      setSavingSample(false);
    }
  }

  async function returnSampleToInbox(sampleId) {
    setSavingSample(true);
    setError(null);
    try {
      const updated = await samplesRepository.moveToInbox(sampleId);
      replaceSample(updated);
      return updated;
    } catch (error) {
      setError(error.message);
      throw error;
    } finally {
      setSavingSample(false);
    }
  }

  async function refreshSongData() {
    const [detail, matches] = await Promise.all([
      songsRepository.get(songId),
      songsRepository.possibleMatches(songId),
    ]);
    setSong(detail.song);
    setSamples(detail.samples);
    setPossibleMatchSamples(matches.samples);
    if (suggestionsOpened) await reloadCandidates();
  }

  async function inheritSampleSongMetadata(sampleId, options) {
    setSavingSample(true);
    setError(null);
    try {
      const updated = await samplesRepository.inheritSongMetadata(sampleId, options);
      replaceSample(updated);
      return updated;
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
      const duplicate = await samplesRepository.duplicate(sample.id);
      await refreshSongData();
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
      const result = await samplesRepository.delete(sample.id);
      setSelectedSampleId(null);
      if (player.playingSampleId === sample.id) {
        player.stop();
      }
      await refreshSongData();
      return result;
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
      await samplesRepository.updateTags(sampleId, categoryId, tagIds);
      await refreshSongData();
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
      await samplesRepository.assignToSong(sampleId, targetSong?.id ?? null);
      await refreshSongData();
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
      const result = await songsRepository.createFromSample(sample.id);
      setSongs((current) => [result.song, ...current]);
      await refreshSongData();
      setSelectedSampleId(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function applySongMetadataToSamples() {
    setSavingSong(true);
    setError(null);
    try {
      await songsRepository.applyMetadataToSamples(song.id);
      await refreshSongData();
      setInheritMetadataOpen(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSong(false);
    }
  }

  async function updateSong(songIdToUpdate, changes) {
    setSavingSong(true);
    setError(null);
    try {
      const updatedSong = await songsRepository.update(songIdToUpdate, changes);
      setSong(updatedSong);
      setSamples((current) => current.map((sample) =>
        sample.song?.id === updatedSong.id
          ? {
              ...sample,
              song: {
                ...sample.song,
                ...updatedSong,
              },
            }
          : sample
      ));
      setPossibleMatchSamples((current) => current.map((sample) =>
        sample.song?.id === updatedSong.id
          ? {
              ...sample,
              song: {
                ...sample.song,
                ...updatedSong,
              },
            }
          : sample
      ));
      setCandidateSamples((current) => current.map((sample) =>
        sample.song?.id === updatedSong.id
          ? {
              ...sample,
              song: {
                ...sample.song,
                ...updatedSong,
              },
            }
          : sample
      ));
      return updatedSong;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSong(false);
    }
  }

  async function deleteSong() {
    setSavingSong(true);
    setError(null);
    try {
      await songsRepository.delete(song.id);
      navigate(-1);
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
      setSong(
        await songsRepository.updateTags(
          songIdToUpdate,
          categoryId,
          tagIds,
        ),
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingSong(false);
    }
  }

  async function reloadCandidates() {
    const data = await songsRepository.suggestions(songId, {
      purpose: requestedPurpose,
      matchTimeSignature,
    });
    setCandidateSamples(data.samples);
  }
  async function openSuggestions() {
    setSuggestionsOpened(true);
    const data = await songsRepository.suggestions(songId, {
      purpose: requestedPurpose,
      matchTimeSignature,
    });
    setCandidateSamples(data.samples);
  }
  async function rejectPossibleMatch(sample) {
    await songsRepository.rejectPossibleMatch(song.id, sample.id);
    setPossibleMatchSamples((current) => current.filter((item) => item.id !== sample.id));
  }

  async function addSampleToSong(sample) {
    if (addingSampleIds.has(sample.id)) return;
    setAddingSampleIds((current) => new Set(current).add(sample.id));
    setError(null);
    try {
      await samplesRepository.assignToSong(sample.id, song.id);
      setSamples((current) => [
        { ...sample, song },
        ...current.filter((item) => item.id !== sample.id),
      ]);
      setCandidateSamples((current) =>
        current.filter((item) => item.id !== sample.id),
      );
      setPossibleMatchSamples((current) =>
        current.filter((item) => item.id !== sample.id),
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

  useEffect(() => {
    if (suggestionsOpened) reloadCandidates();
  }, [requestedPurpose, matchTimeSignature]);
    function handlePreviewPlaybackStart() {}

  async function handlePlay(sample) {
    await player.playOrToggle(sample);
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
            onClick={() => navigate("/")}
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
              onClick={() => navigate("/")}
            >
              Back
            </Button>

            <Group gap="xs">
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

          <Paper withBorder p={{ base: "sm", sm: "md" }}>
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <StatusIndicator
                  status={songStatus(song)}
                  showEmoji={showStatusIcons}
                />
                <Title order={1} size="h2">
                  {song.title}
                </Title>
                {serverAvailable &&
                samples.length > 0 &&
                canApplySongMetadata && (
                  <ActionIcon
                    variant="subtle"
                    aria-label="Apply song tempo and time signature to samples"
                    title="Apply song tempo & time signature to samples"
                    onClick={() => setInheritMetadataOpen(true)}
                  >
                    <Group gap={0} wrap="nowrap">
                      <IconArrowDown
                        size={13}
                        stroke={2}
                        aria-hidden="true"
                      />
                    </Group>
                  </ActionIcon>
                )}
                {serverAvailable && (
                  <>
                    <ActionIcon
                      variant="subtle"
                      aria-label="Edit song"
                      title="Edit song"
                      onClick={() => setSongEditorOpened(true)}
                    >
                      <IconPencil size={20} stroke={1.8} aria-hidden="true" />
                    </ActionIcon>
                    <ActionIcon
                      variant="subtle"
                      aria-label="Arrange song"
                      title="Arrange"
                      onClick={() => navigate(`/songs/${songId}/arrange`)}
                    >
                      <IconReorder size={20} stroke={1.8} aria-hidden="true" />
                    </ActionIcon>
                  </>
                )}
              </Group>
              
              <TagSummary tags={song.tags} />
              
              <Group gap="xs">
                {(song.bpm != null || (song.time_signature && song.time_signature !== "Unknown")) && (
                  <Group gap={5} wrap="nowrap">
                    <Text size="sm" c="dimmed">
                      {[
                        song.bpm != null ? `${Math.round(song.bpm)} BPM` : null,
                        song.time_signature && song.time_signature !== "Unknown"
                          ? song.time_signature
                          : null,
                      ].filter(Boolean).join(" · ")}
                    </Text>
                  </Group>
                )}

                {song.created_at && (
                  <>
                    {(song.bpm != null || (song.time_signature && song.time_signature !== "Unknown")) && (
                      <Text size="sm" c="dimmed">•</Text>
                    )}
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
              Samples
            </Title>
            <SampleList
              samples={activeSongSamples}
              onPlay={handlePlay}
              audioAvailable={audioAvailable}
              onOpen={serverAvailable ? (sample) => setSelectedSampleId(sample.id) : undefined}
              playingSampleId={player.playingSampleId}
              isPlaying={player.isPlaying}
              showStatusEmoji={showStatusIcons}
              showStatusBackground={showStatusBackground}
              prependSongShorthand={prependSongShorthand}
              emptyMessage={
                filterSongSamples && activeFilterCount > 0
                  ? "No samples in this song match the current filters."
                  : "This song has no samples yet."
              }
            />
            {hiddenSongSamples.length > 0 && (
              <Accordion variant="contained" mt="xs">
                <Accordion.Item value="hidden-song-samples">
                  <Accordion.Control>
                    Show hidden samples ({hiddenSongSamples.length})
                  </Accordion.Control>
                  <Accordion.Panel>
                    <SampleList
                      samples={hiddenSongSamples}
                      onPlay={handlePlay}
                      audioAvailable={audioAvailable}
                      onOpen={serverAvailable
                        ? (sample) => setSelectedSampleId(sample.id)
                        : undefined}
                      playingSampleId={player.playingSampleId}
                      isPlaying={player.isPlaying}
                      showStatusEmoji={showStatusIcons}
                      showStatusBackground={showStatusBackground}
                      prependSongShorthand={prependSongShorthand}
                    />
                  </Accordion.Panel>
                </Accordion.Item>
              </Accordion>
            )}
          </Stack>
          {possibleMatchSamples.length > 0 && (
            <Stack gap="xs">
              <Button variant="subtle" size="compact-sm" onClick={() => setPossibleMatchesOpened((value) => !value)}>
                {possibleMatchSamples.length} other possible {possibleMatchSamples.length === 1 ? "match" : "matches"}
              </Button>
              {possibleMatchesOpened && (
                <SampleList
                  samples={possibleMatchSamples}
                  onPlay={handlePlay}
                  audioAvailable={audioAvailable}
                  onOpen={(sample) => setSelectedSampleId(sample.id)}
                  playingSampleId={player.playingSampleId}
                  isPlaying={player.isPlaying}
                  showRecommendationInfo
                  onAddToSong={addSampleToSong}
                  onRejectMatch={rejectPossibleMatch}
                  addingSampleIds={addingSampleIds}
                />
              )}
            </Stack>
          )}
          {serverAvailable && !suggestionsOpened && (
            <Button variant="light" onClick={openSuggestions}>Find suggested samples</Button>
          )}
          {serverAvailable && suggestionsOpened && (
            <Stack gap="xs">
              <Group justify="space-between" align="center">
                <Title order={2} size="h4">Suggested samples</Title>
                <Badge variant="light">{visibleCandidateSamples.length}</Badge>
              </Group>
              <Select
                label="Looking for:"
                data={purposeOptions}
                value={requestedPurpose ?? ""}
                onChange={(value) => setRequestedPurpose(value || null)}
                allowDeselect={false}
                searchable
                clearable={false}
              />
              <Switch
                label="Match time signature"
                checked={matchTimeSignature}
                onChange={(event) => setMatchTimeSignature(event.currentTarget.checked)}
              />
              <SampleList
                samples={visibleCandidateSamples}
                onPlay={handlePlay}
                audioAvailable={audioAvailable}
                onOpen={(sample) => setSelectedSampleId(sample.id)}
                playingSampleId={player.playingSampleId}
                isPlaying={player.isPlaying}
                showStatusEmoji={showStatusIcons}
                showStatusBackground={showStatusBackground}
                showRecommendationInfo
                onAddToSong={addSampleToSong}
                addingSampleIds={addingSampleIds}
                emptyMessage="No suggested samples are available."
              />
            </Stack>
          )}
        </Stack>
      </Container>

      <SampleEditorDrawer
        sample={selectedSample}
        opened={serverAvailable && selectedSample !== null}
        saving={savingSample}
          onPreviewPlaybackStart={handlePreviewPlaybackStart}
          stopPreviewPlaybackToken={stopPreviewPlaybackToken}
        categories={tagCategories.filter(
          (category) => category.applies_to_samples
        )}
        songs={songs}
        onClose={() => {
          const sample = selectedSample;
          setStopPreviewPlaybackToken((current) => current + 1);
          setSelectedSampleId(null);
          reanalyseSampleOnClose(sample, (sampleId) =>
            reanalyseSample(sampleId).catch(() => {})
          );
        }}
        onUpdate={updateSample}
        onUpdateSong={updateSong}
        onInheritSongMetadata={inheritSampleSongMetadata}
        onTagsChange={updateSampleTags}
        onAssignSong={(targetSong) =>
          moveSampleToSong(selectedSample.id, targetSong)
        }
        onRemoveSong={() =>
          moveSampleToSong(selectedSample.id, null)
        }
        onCreateSong={() => createSongFromSample(selectedSample)}
        onLeaveUnassigned={() => leaveSampleUnassigned(selectedSample.id)}
        onReturnToInbox={() => returnSampleToInbox(selectedSample.id)}
        onReview={() => reviewSample(selectedSample.id)}
        onReanalyse={reanalyseSample}
        onDuplicate={duplicateSample}
        onDelete={deleteSample}
      />

      <Modal
        opened={inheritMetadataOpen}
        onClose={() => setInheritMetadataOpen(false)}
        title="Apply song metadata to samples?"
        centered
      >
        <Stack>
          <Text>
            Apply {song.bpm != null ? `${Math.round(song.bpm)} BPM` : ""}
            {song.bpm != null && song.time_signature && song.time_signature !== "Unknown" ? " and " : ""}
            {song.time_signature && song.time_signature !== "Unknown" ? song.time_signature : ""}
            {` to ${samples.length} ${samples.length === 1 ? "sample" : "samples"}?`}
          </Text>
          <Text size="sm" c="dimmed">Missing song values will not erase sample values.</Text>
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setInheritMetadataOpen(false)}>Cancel</Button>
            <Button loading={savingSong} onClick={applySongMetadataToSamples}>Apply</Button>
          </Group>
        </Stack>
      </Modal>
            <SongEditorDrawer
        song={song}
        opened={serverAvailable && songEditorOpened}
        categories={tagCategories.filter(
          (category) => category.applies_to_songs
        )}
        saving={savingSong}
        onClose={() => setSongEditorOpened(false)}
        onUpdate={updateSong}
        onTagsChange={updateSongTags}
        onDelete={deleteSong}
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
              Preferences
            </Title>

            <Switch
              label="Normalise volume"
              description="Balance sample playback using measured loudness."
              checked={player.normalisationEnabled}
              onChange={(event) =>
                player.setNormalisationEnabled(event.currentTarget.checked)
              }
            />
            <Switch
              label="Prepend song shorthand"
              description="Prefix assigned sample titles with the song shorthand."
              checked={prependSongShorthand}
              onChange={(event) => {
                const enabled = event.currentTarget.checked;
                setPrependSongShorthand(enabled);
                savePrependSongShorthand(enabled);
              }}
            />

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

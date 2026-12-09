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
  Checkbox,
  Center,
  Container,
  Drawer,
  Group,
  Loader,
  Modal,
  Paper,
  Popover,
  SegmentedControl,
  Stack,
  Switch,
  Text,
  TextInput,
  Title,
  ScrollArea,
} from "@mantine/core";
import {
  IconEye,
  IconMusic,
  IconMusicCheck,
  IconMusicQuestion,
  IconRefresh,
  IconSearch,
  IconSettings,
  IconX,
} from "@tabler/icons-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import MetadataSection from "../components/MetadataSection";
import SampleCard from "../components/SampleCard";
import SampleList from "../components/SampleList";
import SampleFilterDrawer from "../components/SampleFilterDrawer";
import SampleEditorDrawer from "../components/SampleEditorDrawer";
import { useSampleFilters } from "../context/SampleFilterContext";
import { useAudioSync } from "../context/AudioSyncContext";
import { useSamplePlayer } from "../audio/useSamplePlayer";
import { useServerStatus } from "../context/ServerStatusContext";
import StatusIndicator, { getStatusBackground } from "../components/StatusIndicator";
import SongEditorDrawer from "../components/SongEditorDrawer";
import OfflineStoragePanel from "../components/OfflineStoragePanel";
import SongPicker from "../components/SongPicker";
import { ingestRepository } from "../data/ingestRepository";
import { libraryRepository } from "../data/libraryRepository";
import { samplesRepository } from "../data/samplesRepository";
import { songsRepository } from "../data/songsRepository";
import "../components/SampleCard.css";
import TagSummary from "../components/TagSummary";
import {
  isSampleReviewed,
  reanalyseSampleOnClose,
} from "../utils/sampleReview";
import { splitVisibleSongSamples } from "../utils/sampleStatus";
import {
  readPrependSongShorthand,
  savePrependSongShorthand,
} from "../utils/songShorthand";


export const STATUS_ORDER = {
  Current: 0,
  Finished: 4,
  Recorded: 5,
  Abandoned: 6,
};

const NO_STATUS_ORDER = 1;
const INBOX_ORDER = 2;
const UNASSIGNED_ORDER = 3;
const VISIBILITY_STORAGE_KEY = "porter.samples.visibility.v1";
export const DEFAULT_VISIBILITY = {
  current: true,
  finished: false,
  recorded: false,
  abandoned: false,
  noStatus: true,
  inbox: true,
  unallocated: true,
};
export function allSamplesVisible() {
  return Object.fromEntries(
    Object.keys(DEFAULT_VISIBILITY).map((key) => [key, true]),
  );
}

export function noSamplesVisible() {
  return Object.fromEntries(
    Object.keys(DEFAULT_VISIBILITY).map((key) => [key, false]),
  );
}

export function songStatus(song) {
  return song?.status ?? null;
}

export function readSamplesVisibility() {
  if (typeof localStorage === "undefined") return DEFAULT_VISIBILITY;
  try {
    const saved = JSON.parse(
      localStorage.getItem(VISIBILITY_STORAGE_KEY) ?? "{}",
    );
    if (!saved || typeof saved !== "object" || Array.isArray(saved)) {
      return DEFAULT_VISIBILITY;
    }
    return Object.fromEntries(
      Object.entries(DEFAULT_VISIBILITY).map(([key, fallback]) => [
        key,
        typeof saved[key] === "boolean" ? saved[key] : fallback,
      ]),
    );
  } catch (error) {
    console.error("Unable to read Samples visibility preferences", error);
    return DEFAULT_VISIBILITY;
  }
}

function saveSamplesVisibility(visibility) {
  if (typeof localStorage === "undefined") return;
  try {
    localStorage.setItem(VISIBILITY_STORAGE_KEY, JSON.stringify(visibility));
  } catch (error) {
    console.error("Unable to save Samples visibility preferences", error);
  }
}

export function filterSamplesBySongTitle(samples, search) {
  const query = search.trim().toLocaleLowerCase();
  if (!query) return samples;

  return samples.filter((sample) => {
    const searchableTitles = [
      sample.song?.title,
      sample.title,
      sample.filename,
    ];

    return searchableTitles.some((title) =>
      title?.toLocaleLowerCase().includes(query)
    );
  });
}

export function filterSamplesByReview(samples, reviewFilter) {
  if (reviewFilter === "reviewed") {
    return samples.filter(isSampleReviewed);
  }
  if (reviewFilter === "not-reviewed") {
    return samples.filter((sample) => !isSampleReviewed(sample));
  }
  return samples;
}

export function replaceSampleCategoryTags(sample, category, tagIds) {
  if (!category) return sample;
  const categoryTagIds = new Set(
    category.tags.map((tag) => tag.id)
  );
  const existing = (sample.tags ?? []).filter(
    (tag) => !categoryTagIds.has(tag.id)
  );
  const selected = category.tags
    .filter((tag) => tagIds.includes(tag.id))
    .map((tag) => ({
      ...tag,
      category_id: category.id,
      category: category.name,
      color: category.color ?? "gray",
    }));
  return { ...sample, tags: [...existing, ...selected] };
}

export function groupSamples(samples) {
  const grouped = new Map();
  for (const sample of samples) {
    const key = sample.song
      ? `song:${sample.song.id}`
      : sample.allocation_status === "unallocated"
        ? "unassigned"
        : "inbox";
    if (!grouped.has(key)) {
      grouped.set(key, { key, song: sample.song, samples: [] });
    }
    grouped.get(key).samples.push(sample);
  }
  return Array.from(grouped.values()).sort(compareSampleGroups);
}

function compareSampleGroups(first, second) {
  const groupOrder = (group) => {
    if (group.key === "inbox") return INBOX_ORDER;
    if (group.key === "unassigned") return UNASSIGNED_ORDER;
    return STATUS_ORDER[songStatus(group.song)] ?? NO_STATUS_ORDER;
  };
  const orderDifference = groupOrder(first) - groupOrder(second);
  if (orderDifference !== 0) return orderDifference;
  if (
    ["inbox", "unassigned"].includes(first.key)
    || ["inbox", "unassigned"].includes(second.key)
  ) {
    return 0;
  }
  return first.song.title.localeCompare(second.song.title);
}

export function sectionVisibilityKey(group) {
  if (group.key === "inbox") return "inbox";
  if (group.key === "unassigned") return "unallocated";
  const status = songStatus(group.song);
  return status == null || !["Current", "Finished", "Recorded", "Abandoned"].includes(status)
    ? "noStatus"
    : status.toLocaleLowerCase();
}

export function filterVisibleSampleGroups(groups, visibility, filterSampleList) {
  return groups
    .filter((group) => visibility[sectionVisibilityKey(group)] !== false)
    .map((group) => {
      const filtered = filterSampleList(group.samples);
      if (!group.song) {
        return { ...group, samples: filtered, hiddenCount: 0 };
      }
      const { visible, hidden } = splitVisibleSongSamples(filtered);
      return {
        ...group,
        samples: visible,
        hiddenCount: hidden.length,
      };
    })
    .filter((group) => group.samples.length > 0 || group.hiddenCount > 0);
}

const VISIBILITY_OPTIONS = [
  {
    title: "Songs",
    options: [
      ["current", "Current"],
      ["finished", "Finished"],
      ["recorded", "Recorded"],
      ["abandoned", "Abandoned"],
      ["noStatus", "No status"],
    ],
  },
  {
    title: "Other",
    options: [
      ["inbox", "Inbox"],
      ["unallocated", "Unallocated"],
    ],
  },
];

export function SampleVisibilityPopover({ visibility, onChange }) {
  function setOption(key, checked) {
    const next = { ...visibility, [key]: checked };
    saveSamplesVisibility(next);
    onChange(next);
  }

  return (
    <Popover width={230} position="bottom-end" shadow="md">
      <Popover.Target>
        <ActionIcon
          variant="subtle"
          size="lg"
          aria-label="Show sections"
          title="Show sections"
        >
          <IconEye size={20} stroke={1.8} aria-hidden="true" />
        </ActionIcon>
      </Popover.Target>
      <Popover.Dropdown>
        <Stack gap="sm">
          <Group justify="space-between">
            <Text fw={650}>Show</Text>
            <Group gap={0}>
              <Button
                variant="subtle"
                size="compact-xs"
                onClick={() => {
                  const next = allSamplesVisible();
                  saveSamplesVisibility(next);
                  onChange(next);
                }}
              >
                Show all
              </Button>
              <Button
                variant="subtle"
                size="compact-xs"
                onClick={() => {
                  const next = noSamplesVisible();
                  saveSamplesVisibility(next);
                  onChange(next);
                }}
              >
                None
              </Button>
            </Group>
          </Group>
          {VISIBILITY_OPTIONS.map((section) => (
            <Stack key={section.title} gap={4}>
              <Text size="xs" fw={700} c="dimmed">
                {section.title}
              </Text>
              {section.options.map(([key, label]) => (
                <Checkbox
                  key={key}
                  label={label}
                  checked={visibility[key]}
                  onChange={(event) =>
                    setOption(key, event.currentTarget.checked)
                  }
                />
              ))}
            </Stack>
          ))}
        </Stack>
      </Popover.Dropdown>
    </Popover>
  );
}

export function SongTitleSearch({ value, onChange }) {
  return (
    <TextInput
      aria-label="Search samples by song or sample title"
      placeholder="Search by song or sample title"
      style={{ flex: "1 1 0", minWidth: 0, width: "100%" }}
      value={value}
      onChange={(event) => onChange(event.currentTarget.value)}
      leftSection={<IconSearch size={18} aria-hidden="true" />}
      rightSection={
        value ? (
          <ActionIcon
            variant="subtle"
            color="gray"
            size="sm"
            aria-label="Clear song search"
            onClick={() => onChange("")}
          >
            <IconX size={16} aria-hidden="true" />
          </ActionIcon>
        ) : undefined
      }
    />
  );
}

export function BulkReanalysisActions({
  sampleCount,
  running,
  onManageTags,
  onReanalyse,
}) {
  const [confirmationOpen, setConfirmationOpen] = useState(false);

  return (
    <>
      <Group gap="xs" grow>
        <Button variant="light" onClick={onManageTags}>
          Tags
        </Button>
        <Button
          variant="light"
          leftSection={<IconRefresh size={18} />}
          loading={running}
          disabled={running}
          onClick={() => setConfirmationOpen(true)}
        >
          Re-analyse
        </Button>
      </Group>
      <Modal
        opened={confirmationOpen}
        onClose={() => {
          if (!running) setConfirmationOpen(false);
        }}
        title="Re-analyse all samples?"
        centered
      >
        <Stack>
          <Text>{sampleCount} samples will be analysed again.</Text>
          <Text size="sm" c="dimmed">
            Automatically analysed BPM values may be updated. Manual BPM values
            and BPM inherited from songs will be preserved. Time signatures will
            not be changed.
          </Text>
          <Group justify="flex-end">
            <Button
              variant="default"
              disabled={running}
              onClick={() => setConfirmationOpen(false)}
            >
              Cancel
            </Button>
            <Button
              leftSection={<IconRefresh size={18} />}
              loading={running}
              disabled={running}
              onClick={async () => {
                if (running) return;
                await onReanalyse();
                setConfirmationOpen(false);
              }}
            >
              Re-analyse
            </Button>
          </Group>
        </Stack>
      </Modal>
    </>
  );
}

export default function SamplesPage() {
  const navigate = useNavigate();
  const { filterSamples, activeFilterCount } = useSampleFilters();
  const { serverAvailable } = useServerStatus();
  const { audioAvailable, ensureAudioAvailable } = useAudioSync();
  const [samples, setSamples] = useState([]);
  const [tagCategories, setTagCategories] = useState([]);
  const [songs, setSongs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [movingSampleId, setMovingSampleId] = useState(null);
  const [stopPreviewPlaybackToken, setStopPreviewPlaybackToken] = useState(0);
  const player = useSamplePlayer();
  const [selectedSampleId, setSelectedSampleId] = useState(null);
  const [selectedSongId, setSelectedSongId] = useState(null);
  const [savingSample, setSavingSample] = useState(false);
  const [savingSong, setSavingSong] = useState(false);
  const [controlsOpened, setControlsOpened] = useState(false);
  const [prependSongShorthand, setPrependSongShorthand] = useState(
    readPrependSongShorthand,
  );
  const [showStatusEmoji, setShowStatusEmoji] = useState(true);
  const [showStatusBackground, setShowStatusBackground] = useState(true);
  const [songSearch, setSongSearch] = useState("");
  const [reviewFilter, setReviewFilter] = useState("all");
  const [visibility, setVisibility] = useState(readSamplesVisibility);
  const [bulkReanalysing, setBulkReanalysing] = useState(false);
  const [bulkReanalysisMessage, setBulkReanalysisMessage] = useState(null);
  const [bulkReanalysisError, setBulkReanalysisError] = useState(null);
  const [ingestRunning, setIngestRunning] = useState(false);
  const [ingestMessage, setIngestMessage] = useState(null);
  const ingestFinishedRef = useRef(false);
  const ingestStartedRef = useRef(false);

  const selectedSample = samples.find((sample) => sample.id === selectedSampleId) ?? null;
  const selectedSong = samples.find((sample) => sample.song?.id === selectedSongId)?.song ?? null;

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 250, tolerance: 8 } })
  );

  useEffect(() => {
    if (!serverAvailable) {
      setSelectedSampleId(null);
      setSelectedSongId(null);
    }
  }, [serverAvailable]);

  useEffect(() => {
    const controller = new AbortController();
    async function loadPageData() {
      try {
        const data = await libraryRepository.load({
          signal: controller.signal,
        });
        setSamples(data.samples);
        setTagCategories(data.tagCategories);
        setSongs(data.songs);
      } catch (err) {
        if (err.name !== "AbortError") {
          console.error("SamplesPage initial library load failed", err);
          setError(err.message);
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    loadPageData();
    return () => controller.abort();
  }, []);

  async function refreshSamplesAndSongs() {
    const data = await libraryRepository.refreshSamplesAndSongs();
    setSamples(data.samples);
    setSongs(data.songs);
  }

  function ingestSuccessMessage(status) {
    const created = status.samples_created ?? status.new_samples ?? 0;
    const existing = status.existing_samples ?? status.samples_existing ?? 0;
    return `Ingest completed: ${created} new sample${created === 1 ? "" : "s"}, ${existing} existing.`;
  }

  async function checkIngestStatus(signal) {
    const status = await ingestRepository.status({ signal });
    if (status.status === "running") {
      ingestFinishedRef.current = false;
      setIngestRunning(true);
      return;
    }
    setIngestRunning(false);
    if (status.status === "completed" && !ingestFinishedRef.current) {
      ingestFinishedRef.current = true;
      await refreshSamplesAndSongs();

      if (ingestStartedRef.current) {
        setIngestMessage(ingestSuccessMessage(status));
      }

      ingestStartedRef.current = false;
    }
  }

  useEffect(() => {
    if (!serverAvailable) return undefined;
    const controller = new AbortController();
    checkIngestStatus(controller.signal).catch((err) => {
      if (err.name !== "AbortError") setError(err.message);
    });
    return () => controller.abort();
  }, [serverAvailable]);

  useEffect(() => {
    if (!serverAvailable || !ingestRunning) return undefined;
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
  }, [ingestRunning, serverAvailable]);

  async function startIngest() {
    setError(null);
    setIngestMessage(null);
    ingestFinishedRef.current = false;
    try {
      await ingestRepository.start();
      ingestStartedRef.current = true;
      setIngestRunning(true);
    } catch (err) {
      if (err.status === 409) {
        setIngestRunning(true);
        return;
      }
      setIngestRunning(false);
      setError(err.message);
    }
  }

  const groups = useMemo(
    () => filterVisibleSampleGroups(
      groupSamples(samples),
      visibility,
      (groupSamplesList) => filterSamplesByReview(
        filterSamplesBySongTitle(
          filterSamples(groupSamplesList),
          songSearch,
        ),
        reviewFilter,
      ),
    ),
    [filterSamples, reviewFilter, samples, songSearch, visibility],
  );
  const noSectionsSelected = Object.values(visibility).every(
    (visible) => !visible
  );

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
      const updatedSong = await songsRepository.update(songId, changes);
      replaceSong(updatedSong);
      return updatedSong;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSong(false);
    }
  }

  async function deleteSong(song) {
    setSavingSong(true);
    setError(null);
    try {
      await songsRepository.delete(song.id);
      setSelectedSongId(null);
      setSamples((current) => current.map((sample) =>
        sample.song?.id === song.id
          ? { ...sample, song: null, allocation_status: "unallocated" }
          : sample
      ));
      setSongs((current) => current.filter((item) => item.id !== song.id));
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
      replaceSong(
        await songsRepository.updateTags(songId, categoryId, tagIds),
      );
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
      const updatedSample = await samplesRepository.update(sampleId, changes);
      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId ? { ...sample, ...updatedSample } : sample,
        ),
      );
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
      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId
            ? { ...sample, ...updatedSample }
            : sample,
        ),
      );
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
      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId
            ? { ...sample, ...response.sample }
            : sample,
        ),
      );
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
      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId ? { ...sample, ...updated } : sample
        ),
      );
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
      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId ? { ...sample, ...updated } : sample
        ),
      );
      return updated;
    } catch (error) {
      setError(error.message);
      throw error;
    } finally {
      setSavingSample(false);
    }
  }

  async function reanalyseAllSamples() {
    if (bulkReanalysing) return;
    setBulkReanalysing(true);
    setError(null);
    setBulkReanalysisMessage(null);
    setBulkReanalysisError(null);
    try {
      const summary = await samplesRepository.reanalyseAll();
      setBulkReanalysisMessage(
        `Re-analysis complete: ${summary.analysed} analysed, ${summary.bpm_updated} BPM values updated, ${summary.failed} failed.`,
      );
      await refreshSamplesAndSongs();
      return true;
    } catch (err) {
      setError(err.message);
      setBulkReanalysisError(err.message);
    } finally {
      setBulkReanalysing(false);
    }
  }

  async function duplicateSample(sample) {
    setSavingSample(true);
    setError(null);
    try {
      const duplicate = await samplesRepository.duplicate(sample.id);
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

  async function inheritSampleSongMetadata(sampleId, options) {
    setSavingSample(true);
    setError(null);

    try {
      const updated = await samplesRepository.inheritSongMetadata(
        sampleId,
        options,
      );

      setSamples((current) =>
        current.map((sample) =>
          sample.id === sampleId
            ? { ...sample, ...updated }
            : sample,
        ),
      );

      return updated;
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
      setSamples((current) =>
        current.filter((item) => item.id !== sample.id),
      );
      setSelectedSampleId(null);
      if (player.playingSampleId === sample.id) {
        player.stop();
      }
      return result;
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
      return replaceSampleCategoryTags(sample, category, tagIds);
    }));
    try {
      const response = await samplesRepository.updateTags(
        sampleId,
        categoryId,
        tagIds,
      );
      setSamples((current) => current.map((sample) =>
        sample.id === response.sample_id
          ? replaceSampleCategoryTags(sample, category, response.tag_ids)
          : sample
      ));
    } catch (err) {
      setSamples(previousSamples);
      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function assignSampleToSong(sampleId, songId) {
    return samplesRepository.assignToSong(sampleId, songId);
  }

  async function moveSampleToSong(sampleId, song) {
    setMovingSampleId(sampleId);
    setError(null);
    try {
      const result = await assignSampleToSong(sampleId, song?.id ?? null);
      setSamples((current) => current.map((sample) =>
        sample.id === sampleId
          ? {
              ...sample,
              song: song ?? null,
              triaged_at: result.triaged_at,
              allocation_status: result.allocation_status,
            }
          : sample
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
      const result = await songsRepository.createFromSample(sample.id);
      setSongs((current) => [result.song, ...current]);
      setSamples((current) =>
        current.map((item) =>
          item.id === sample.id
            ? {
                ...item,
                song: result.song,
                allocation_status: null,
              }
            : item,
        ),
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
          await moveSampleToSong(sourceSampleId, null);
        } else if (target.groupKey === "unassigned") {
          await moveSampleToSong(sourceSampleId, null);
        } else {
          await moveSampleToSong(sourceSampleId, target.song);
        }
      } else if (target.type === "sample") {
        if (target.sample.song) {
          await moveSampleToSong(sourceSampleId, target.sample.song);
        } else {
          const result = await songsRepository.createFromSamples([
            sourceSampleId,
            target.sample.id,
          ]);
          setSamples((current) => current.map((sample) =>
            result.sample_ids.includes(sample.id)
              ? { ...sample, song: result.song, allocation_status: null }
              : sample
          ));
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  function handlePreviewPlaybackStart() {}

  async function handlePlay(sample) {
    await player.playOrToggle(sample);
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

            <Group gap={4}>
              <SampleVisibilityPopover
                visibility={visibility}
                onChange={setVisibility}
              />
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

          <Group align="end" wrap="nowrap" gap="xs">
            <SongTitleSearch
              value={songSearch}
              onChange={setSongSearch}
            />
            <SegmentedControl
              aria-label="Sample review status"
              value={reviewFilter}
              onChange={setReviewFilter}
              data={[
                {
                  label: (
                    <IconMusic
                      size={18}
                      aria-label="Show all samples"
                      title="Show all samples"
                    />
                  ),
                  value: "all",
                },
                {
                  label: (
                    <IconMusicCheck
                      size={18}
                      aria-label="Show reviewed samples"
                      title="Show reviewed samples"
                    />
                  ),
                  value: "reviewed",
                },
                {
                  label: (
                    <IconMusicQuestion
                      size={18}
                      aria-label="Show samples not reviewed"
                      title="Show samples not reviewed"
                    />
                  ),
                  value: "not-reviewed",
                },
              ]}
            />
          </Group>

          {error && <Alert color="red" title="Something went wrong" withCloseButton onClose={() => setError(null)}>{error}</Alert>}
          {ingestMessage && (
            <Alert color="green" title="Ingest complete" withCloseButton onClose={() => setIngestMessage(null)}>
              {ingestMessage}
            </Alert>
          )}
          {groups.length === 0 ? (
            <Paper withBorder p="xl">
              <Text c="dimmed" ta="center">
                {noSectionsSelected
                  ? "No sections selected. Use Show sections to choose what to display."
                  : activeFilterCount > 0
                      || songSearch.trim()
                      || reviewFilter !== "all"
                    ? "No samples match the current filters."
                    : "No samples in the selected sections."}
              </Text>
            </Paper>
          ) : (
            <DndContext sensors={serverAvailable ? sensors : []} collisionDetection={pointerWithin} onDragEnd={serverAvailable ? handleDragEnd : undefined}>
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
                      audioAvailable={audioAvailable}
                      onOpen={serverAvailable ? (item) => setSelectedSampleId(item.id) : undefined}
                      playingSampleId={player.playingSampleId}
                      isPlaying={player.isPlaying}
                      showStatusEmoji={showStatusEmoji}
                      showStatusBackground={showStatusBackground}
                      prependSongShorthand={prependSongShorthand}
                      renderSample={(sample, card) => (
                        <DraggableSample
                          key={sample.id}
                          sample={sample}
                          disabled={!serverAvailable || movingSampleId === sample.id}
                        >
                          {card}
                        </DraggableSample>
                      )}
                    />
                    {group.hiddenCount > 0 && (
                      <Text size="xs" c="dimmed" mt={6}>
                        {group.hiddenCount} hidden or redundant{" "}
                        {group.hiddenCount === 1 ? "sample" : "samples"} not
                        shown.
                      </Text>
                    )}
                  </DroppableGroup>
                ))}
              </Stack>
            </DndContext>
          )}
        </Stack>
      </Container>

      <SampleEditorDrawer
        sample={selectedSample}
        opened={serverAvailable && selectedSample !== null}
        saving={savingSample}
          onPreviewPlaybackStart={handlePreviewPlaybackStart}
          stopPreviewPlaybackToken={stopPreviewPlaybackToken}
        categories={tagCategories.filter((category) => category.applies_to_samples)}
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
        onAssignSong={(song) =>
          moveSampleToSong(selectedSample.id, song)
        }
        onRemoveSong={() =>
          moveSampleToSong(selectedSample.id, null)
        }
        onCreateSong={() =>
          createSongFromSample(selectedSample)
        }
        onLeaveUnassigned={() => leaveSampleUnassigned(selectedSample.id)}
        onReturnToInbox={() => returnSampleToInbox(selectedSample.id)}
        onReview={() => reviewSample(selectedSample.id)}
        onReanalyse={reanalyseSample}
        onDuplicate={duplicateSample}
        onDelete={deleteSample}
      />

      <SongEditorDrawer
        song={selectedSong}
        opened={serverAvailable && selectedSong !== null}
        categories={tagCategories.filter((category) => category.applies_to_songs)}
        saving={savingSong}
        onClose={() => setSelectedSongId(null)}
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
        scrollAreaComponent={ScrollArea.Autosize}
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
            <Title order={3} size="h5">Preferences</Title>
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
          <Stack gap="sm" hidden={!serverAvailable}>
            <Title order={3} size="h5">Administration</Title>
            <BulkReanalysisActions
              sampleCount={samples.length}
              running={bulkReanalysing}
              onManageTags={() => {
                setControlsOpened(false);
                navigate("/tags");
              }}
              onReanalyse={reanalyseAllSamples}
            />
            <Group gap="xs" grow>
              <Button
                onClick={startIngest}
                disabled={ingestRunning}
                leftSection={ingestRunning ? <Loader size="xs" /> : undefined}
              >
                {ingestRunning ? "Ingesting…" : "Ingest"}
              </Button>
            </Group>
          </Stack>
          <OfflineStoragePanel />

        </Stack>

      </Drawer>

      {bulkReanalysisMessage && (
        <Alert
          color="green"
          title="Re-analysis complete"
          withCloseButton
          onClose={() => setBulkReanalysisMessage(null)}
          style={{
            position: "fixed",
            right: "var(--mantine-spacing-md)",
            bottom: "var(--mantine-spacing-md)",
            left: "var(--mantine-spacing-md)",
            zIndex: 300,
          }}
        >
          {bulkReanalysisMessage}
        </Alert>
      )}
      {bulkReanalysisError && (
        <Alert
          color="red"
          title="Re-analysis failed"
          withCloseButton
          onClose={() => setBulkReanalysisError(null)}
          style={{
            position: "fixed",
            right: "var(--mantine-spacing-md)",
            bottom: "var(--mantine-spacing-md)",
            left: "var(--mantine-spacing-md)",
            zIndex: 300,
          }}
        >
          {bulkReanalysisError}
        </Alert>
      )}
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
      p={{ base: "sm", sm: "md" }}
      shadow="sm"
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

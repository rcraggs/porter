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
  Alert,
  Badge,
  Box,
  Center,
  Chip,
  Container,
  Divider,
  Drawer,
  Group,
  Loader,
  Paper,
  Stack,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useEffect, useMemo, useRef, useState } from "react";
import SampleCard from "../components/SampleCard";
import "../components/SampleCard.css";

export default function SamplesPage() {
  const [samples, setSamples] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [movingSampleId, setMovingSampleId] = useState(null);
  const [playingSample, setPlayingSample] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [selectedSampleId, setSelectedSampleId] = useState(null);
  const [savingSample, setSavingSample] = useState(false);

  const audioRef = useRef(null);

  const [metadataOptions, setMetadataOptions] = useState({
    purpose: [],
  });

  const selectedSample =
    samples.find((sample) => sample.id === selectedSampleId) ?? null;

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8,
      },
    }),
    useSensor(TouchSensor, {
      activationConstraint: {
        delay: 250,
        tolerance: 8,
      },
    })
  );

  useEffect(() => {
    const controller = new AbortController();

    async function loadPageData() {
      try {
        const [
          samplesResponse,
          optionsResponse,
        ] = await Promise.all([
          fetch("/samples", {
            signal: controller.signal,
          }),
          fetch("/metadata/options", {
            signal: controller.signal,
          }),
        ]);

        if (!samplesResponse.ok) {
          throw new Error(
            `Failed to load samples (${samplesResponse.status})`
          );
        }

        if (!optionsResponse.ok) {
          throw new Error(
            `Failed to load metadata options (${optionsResponse.status})`
          );
        }

        const [
          samplesData,
          optionsData,
        ] = await Promise.all([
          samplesResponse.json(),
          optionsResponse.json(),
        ]);

        setSamples(samplesData);

        setMetadataOptions({
          purpose: optionsData.purpose ?? [],
        });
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

    return () => {
      controller.abort();
    };
  }, []);

  const groups = useMemo(() => {
    const grouped = new Map();

    for (const sample of samples) {
      const key = sample.song
        ? `song:${sample.song.id}`
        : "unassigned";

      if (!grouped.has(key)) {
        grouped.set(key, {
          key,
          song: sample.song,
          samples: [],
        });
      }

      grouped.get(key).samples.push(sample);
    }

    return Array.from(grouped.values()).sort(
      (first, second) => {
        if (first.key === "unassigned") {
          return 1;
        }

        if (second.key === "unassigned") {
          return -1;
        }

        return first.song.title.localeCompare(
          second.song.title
        );
      }
    );
  }, [samples]);

  function openSample(sample) {
    setSelectedSampleId(sample.id);
  }

  function closeSample() {
    setSelectedSampleId(null);
  }

  async function updateSamplePurpose(sampleId, purpose) {
    const previousSample = samples.find(
      (sample) => sample.id === sampleId
    );

    if (!previousSample || savingSample) {
      return;
    }

    setSavingSample(true);
    setError(null);

    setSamples((currentSamples) =>
      currentSamples.map((sample) =>
        sample.id === sampleId
          ? {
              ...sample,
              purpose,
            }
          : sample
      )
    );

    try {
      const response = await fetch(`/samples/${sampleId}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          purpose,
        }),
      });

      if (!response.ok) {
        throw new Error(
          `Failed to update sample (${response.status})`
        );
      }

      const updatedSample = await response.json();

      setSamples((currentSamples) =>
        currentSamples.map((sample) =>
          sample.id === sampleId
            ? {
                ...sample,
                ...updatedSample,
              }
            : sample
        )
      );
    } catch (err) {
      setSamples((currentSamples) =>
        currentSamples.map((sample) =>
          sample.id === sampleId
            ? previousSample
            : sample
        )
      );

      setError(err.message);
    } finally {
      setSavingSample(false);
    }
  }

  async function assignSampleToSong(sampleId, songId) {
    const response = await fetch(
      `/samples/${sampleId}/song`,
      {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          song_id: songId,
        }),
      }
    );

    if (!response.ok) {
      throw new Error(
        `Failed to assign sample (${response.status})`
      );
    }

    return response.json();
  }

  async function moveSampleToSong(sampleId, song) {
    setMovingSampleId(sampleId);
    setError(null);

    try {
      await assignSampleToSong(
        sampleId,
        song?.id ?? null
      );

      setSamples((currentSamples) =>
        currentSamples.map((sample) =>
          sample.id === sampleId
            ? {
                ...sample,
                song: song ?? null,
              }
            : sample
        )
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  async function handleDragEnd(event) {
    const sourceSampleId = Number(event.active.id);
    const target = event.over?.data.current;

    if (!target || sourceSampleId === target.sample?.id) {
      return;
    }

    try {
      if (target.type === "group") {
        await moveSampleToSong(
          sourceSampleId,
          target.song
        );
        return;
      }

      if (target.type === "sample") {
        const targetSample = target.sample;

        if (targetSample.song) {
          await moveSampleToSong(
            sourceSampleId,
            targetSample.song
          );
          return;
        }

        setMovingSampleId(sourceSampleId);
        setError(null);

        const response = await fetch(
          "/songs/from-samples",
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
            },
            body: JSON.stringify({
              sample_ids: [
                sourceSampleId,
                targetSample.id,
              ],
            }),
          }
        );

        if (!response.ok) {
          throw new Error(
            `Failed to create group (${response.status})`
          );
        }

        const result = await response.json();

        setSamples((currentSamples) =>
          currentSamples.map((sample) =>
            result.sample_ids.includes(sample.id)
              ? {
                  ...sample,
                  song: result.song,
                }
              : sample
          )
        );
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setMovingSampleId(null);
    }
  }

  async function renameSong(songId, title) {
    const response = await fetch(
      `/songs/${songId}`,
      {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ title }),
      }
    );

    if (!response.ok) {
      throw new Error(
        `Failed to rename song (${response.status})`
      );
    }

    const updatedSong = await response.json();

    setSamples((currentSamples) =>
      currentSamples.map((sample) =>
        sample.song?.id === songId
          ? {
              ...sample,
              song: updatedSong,
            }
          : sample
      )
    );
  }

  function handlePlay(sample) {
    const audio = audioRef.current;

    if (!audio) {
      return;
    }

    if (playingSample?.id === sample.id) {
      if (audio.paused) {
        audio.play().catch((err) => {
          setError(
            `Audio playback failed: ${err.message}`
          );
        });
      } else {
        audio.pause();
      }

      return;
    }

    setPlayingSample(sample);
    setIsPlaying(false);

    audio.src = sample.audio_url;
    audio.load();

    audio.play().catch((err) => {
      setError(
        `Audio playback failed: ${err.message}`
      );
    });
  }

  if (loading) {
    return (
      <Container
        component="main"
        className="samples-page"
        size="sm"
        py="xl"
      >
        <Stack gap="xl">
          <Title order={1}>Samples</Title>

          <Center py="xl">
            <Stack align="center" gap="sm">
              <Loader size="md" />

              <Text c="dimmed" size="sm">
                Loading samples…
              </Text>
            </Stack>
          </Center>
        </Stack>
      </Container>
    );
  }

  return (
    <>
      <Container
        component="main"
        className="samples-page"
        size="sm"
        py={{ base: "md", sm: "xl" }}
      >
        <Stack gap="lg">
          <Group justify="space-between" align="center">
            <Title order={1}>Samples</Title>

            <Badge
              size="lg"
              variant="light"
              color="blue"
            >
              {samples.length}{" "}
              {samples.length === 1
                ? "sample"
                : "samples"}
            </Badge>
          </Group>

          {error && (
            <Alert
              color="red"
              variant="light"
              title="Something went wrong"
              withCloseButton
              onClose={() => setError(null)}
              role="alert"
            >
              {error}
            </Alert>
          )}

          {groups.length === 0 ? (
            <Paper withBorder radius="md" p="xl">
              <Text c="dimmed" ta="center">
                No samples have been added yet.
              </Text>
            </Paper>
          ) : (
            <DndContext
              sensors={sensors}
              collisionDetection={pointerWithin}
              onDragEnd={handleDragEnd}
            >
              <Stack gap="lg">
                {groups.map((group) => (
                  <DroppableGroup
                    key={group.key}
                    group={group}
                    onRename={renameSong}
                  >
                    {group.samples.map((sample) => (
                      <DraggableSample
                        key={sample.id}
                        sample={sample}
                        disabled={
                          movingSampleId === sample.id
                        }
                      >
                        <SampleCard
                          sample={sample}
                          onPlay={handlePlay}
                          onOpen={openSample}
                          isPlaying={
                            playingSample?.id ===
                              sample.id && isPlaying
                          }
                        />
                      </DraggableSample>
                    ))}
                  </DroppableGroup>
                ))}
              </Stack>
            </DndContext>
          )}

          <audio
            ref={audioRef}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}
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
        purposeOptions={metadataOptions.purpose}
        onClose={closeSample}
        onPurposeChange={updateSamplePurpose}
      />
    </>
  );
}

function SampleEditorDrawer({
  sample,
  opened,
  saving,
  purposeOptions,
  onClose,
  onPurposeChange,
}) {
  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="bottom"
      size="75%"
      radius="lg"
      title="Edit sample"
      overlayProps={{
        backgroundOpacity: 0.45,
        blur: 2,
      }}
      styles={{
        content: {
          maxHeight: "90dvh",
        },
        body: {
          paddingBottom:
            "calc(var(--mantine-spacing-xl) + env(safe-area-inset-bottom))",
        },
      }}
    >
      {sample && (
        <Stack gap="lg">
          <Box>
            <Title order={3} size="h4">
              {sample.filename}
            </Title>

            <Group gap="xs" mt={4}>
              <Text size="sm" c="dimmed">
                {sample.bpm != null
                  ? `${Math.round(sample.bpm)} BPM`
                  : "Unknown BPM"}
              </Text>

              <Text size="sm" c="dimmed" aria-hidden="true">
                •
              </Text>

              <Text size="sm" c="dimmed">
                {sample.time_signature ??
                  "Unknown time signature"}
              </Text>
            </Group>

            {sample.song && (
              <Badge
                mt="sm"
                variant="light"
                color="blue"
              >
                {sample.song.title}
              </Badge>
            )}
          </Box>

          <Divider />

          <Box>
            <Group justify="space-between" mb="sm">
              <Text fw={600}>Purpose</Text>

              {saving && (
                <Group gap={6}>
                  <Loader size="xs" />

                  <Text size="xs" c="dimmed">
                    Saving
                  </Text>
                </Group>
              )}
            </Group>

            <Chip.Group
              multiple
              value={sample.purpose ?? []}
              onChange={(purpose) =>
                onPurposeChange(sample.id, purpose)
              }
            >
              <Group gap="sm">
                {purposeOptions.map((purpose) => (
                  <Chip
                    key={purpose}
                    value={purpose}
                    size="md"
                    radius="xl"
                    disabled={saving}
                  >
                    {purpose}
                  </Chip>
                ))}
              </Group>
            </Chip.Group>

            <Text size="xs" c="dimmed" mt="sm">
              Select every purpose that applies to this
              sample.
            </Text>
          </Box>
        </Stack>
      )}
    </Drawer>
  );
}

function DroppableGroup({
  group,
  children,
  onRename,
}) {
  const { isOver, setNodeRef } = useDroppable({
    id: group.key,
    data: {
      type: "group",
      song: group.song,
    },
  });

  return (
    <Paper
      ref={setNodeRef}
      component="section"
      className={`sample-group ${
        isOver ? "drop-target" : ""
      }`}
      withBorder
      radius="lg"
      p={{ base: "sm", sm: "md" }}
      shadow="xs"
    >
      <Stack gap="sm">
        <Group justify="space-between" wrap="nowrap">
          {group.song ? (
            <EditableSongTitle
              song={group.song}
              onRename={onRename}
            />
          ) : (
            <Title order={2} size="h4">
              Unassigned
            </Title>
          )}

          <Badge
            variant="light"
            color={group.song ? "blue" : "gray"}
            circle
            size="lg"
            style={{ flexShrink: 0 }}
          >
            {group.samples.length}
          </Badge>
        </Group>

        <Stack gap="xs">{children}</Stack>
      </Stack>
    </Paper>
  );
}

function EditableSongTitle({
  song,
  onRename,
}) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(song.title);

  useEffect(() => {
    setTitle(song.title);
  }, [song.title]);

  async function save() {
    const trimmed = title.trim();

    if (!trimmed || trimmed === song.title) {
      setTitle(song.title);
      setEditing(false);
      return;
    }

    setEditing(false);

    try {
      await onRename(song.id, trimmed);
    } catch (error) {
      setTitle(song.title);
      console.error("Failed to rename song:", error);
    }
  }

  if (editing) {
    return (
      <TextInput
        value={title}
        autoFocus
        size="sm"
        aria-label="Song title"
        style={{ flex: 1 }}
        onChange={(event) =>
          setTitle(event.target.value)
        }
        onBlur={save}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.currentTarget.blur();
          }

          if (event.key === "Escape") {
            setTitle(song.title);
            setEditing(false);
          }
        }}
      />
    );
  }

  return (
    <Title
      order={2}
      size="h4"
      className="editable-song-title"
      onDoubleClick={() => setEditing(true)}
      title="Double-click to rename"
      truncate
    >
      {title}
    </Title>
  );
}

function DraggableSample({
  sample,
  disabled,
  children,
}) {
  const {
    attributes,
    listeners,
    setNodeRef: setDraggableRef,
    transform,
    isDragging,
  } = useDraggable({
    id: sample.id,
    disabled,
  });

  const {
    isOver,
    setNodeRef: setDroppableRef,
  } = useDroppable({
    id: `sample:${sample.id}`,
    data: {
      type: "sample",
      sample,
    },
  });

  function setNodeRef(node) {
    setDraggableRef(node);
    setDroppableRef(node);
  }

  const style = transform
    ? {
        transform:
          `translate3d(${transform.x}px, ` +
          `${transform.y}px, 0)`,
      }
    : undefined;

  const className = [
    "sample-wrapper",
    isDragging ? "sample-dragging" : "",
    isOver ? "sample-drop-target" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={className}
      aria-disabled={disabled}
      {...listeners}
      {...attributes}
    >
      {children}
    </div>
  );
}
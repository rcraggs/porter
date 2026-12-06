import {
  ActionIcon,
  Button,
  Group,
  Paper,
  ScrollArea,
  Stack,
  Switch,
  Text,
  TextInput,
} from "@mantine/core";
import { IconX } from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { songsRepository } from "../data/songsRepository";

function songStatus(song) {
  return song?.status ?? null;
}

function newestFirst(first, second) {
  return new Date(second.created_at ?? 0) - new Date(first.created_at ?? 0);
}

function stateForSample(sample) {
  if (sample?.song) return "assigned";
  if (sample?.allocation_status === "unallocated") return "unallocated";
  return "no-song";
}

function inactive(song) {
  return ["Abandoned", "Finished"].includes(songStatus(song));
}

export default function SongPicker({
  sample,
  songs,
  busy = false,
  onAssign,
  onRemove,
  onCreate,
  onLeaveUnassigned,
  onReturnToInbox,
}) {
  const sampleId = sample?.id;
  const songId = sample?.song?.id;
  const [interaction, setInteraction] = useState(null);
  const [includeInactive, setIncludeInactive] = useState(false);
  const [search, setSearch] = useState("");
  const [possibleSongs, setPossibleSongs] = useState([]);
  const [pending, setPending] = useState(false);
  const activeInteraction = interaction?.sampleId === sampleId
    ? interaction
    : null;
  const mode = activeInteraction?.mode ?? stateForSample(sample);
  const assignedSong = activeInteraction?.assignedSong ?? sample?.song ?? null;

  useEffect(() => {
    if (!sampleId || songId) {
      return undefined;
    }

    const controller = new AbortController();
    songsRepository.possibleSongs(sampleId, { signal: controller.signal })
      .then((result) => setPossibleSongs(result.songs ?? []))
      .catch((error) => {
        if (error.name !== "AbortError") setPossibleSongs([]);
      });

    return () => controller.abort();
  }, [sampleId, songId]);

  const availableSongs = useMemo(
    () => [...songs].sort(newestFirst).filter(
      (song) => includeInactive || !inactive(song),
    ),
    [songs, includeInactive],
  );
  const matchingSongs = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    if (!query) return availableSongs;
    return availableSongs.filter((song) =>
      song.title?.toLocaleLowerCase().includes(query)
    );
  }, [availableSongs, search]);

  const disabled = busy || pending;

  function setMode(nextMode, song = null) {
    setInteraction({
      sampleId,
      mode: nextMode,
      assignedSong: song,
    });
  }

  async function run(action, next) {
    if (disabled || !action) return;
    setPending(true);
    try {
      await action();
      next?.();
    } finally {
      setPending(false);
    }
  }

  async function assign(song) {
    if (!onAssign) return;
    await run(
      () => onAssign(song),
      () => {
        setMode("assigned", song);
        setSearch("");
      },
    );
  }

  if (mode === "assigned") {
    const song = assignedSong ?? sample?.song;
    return (
      <Paper withBorder p="md">
        <Group justify="space-between" wrap="nowrap">
          <Text fw={600} truncate="end" title={song?.title}>
            {song?.title}
          </Text>
          {onRemove && (
            <ActionIcon
              variant="subtle"
              color="red"
              aria-label={`Remove from ${song?.title}`}
              title="Remove song assignment"
              disabled={disabled}
              onClick={() => run(onRemove, () => {
                setMode("no-song");
              })}
            >
              <IconX size={18} aria-hidden="true" />
            </ActionIcon>
          )}
        </Group>
      </Paper>
    );
  }

  if (mode === "unallocated") {
    return (
      <Paper withBorder p="md">
        <Group justify="space-between" wrap="nowrap">
          <Text fw={600}>Unallocated</Text>
          {onReturnToInbox && (
            <ActionIcon
              variant="subtle"
              color="red"
              aria-label="Return sample to Inbox"
              title="Return to Inbox"
              disabled={disabled}
              onClick={() => run(onReturnToInbox, () => setMode("no-song"))}
            >
              <IconX size={18} aria-hidden="true" />
            </ActionIcon>
          )}
        </Group>
      </Paper>
    );
  }

  if (mode === "choosing") {
    return (
      <Paper withBorder p="md">
        <Stack gap="sm">
          <Group justify="space-between" wrap="nowrap">
            <Text fw={600}>Choose song</Text>
            <ActionIcon
              variant="subtle"
              aria-label="Close song chooser"
              title="Close song chooser"
              disabled={disabled}
              onClick={() => {
                setSearch("");
                setMode("no-song");
              }}
            >
              <IconX size={18} aria-hidden="true" />
            </ActionIcon>
          </Group>

          {possibleSongs.length > 0 && (
            <Stack gap="xs">
              <Text size="sm" fw={600}>Suggested songs</Text>
              <Group gap="xs">
                {possibleSongs.map((song) => (
                  <Button
                    key={song.id}
                    variant="light"
                    size="compact-sm"
                    disabled={disabled || !onAssign}
                    onClick={() => assign(song)}
                    title={song.title}
                    style={{ maxWidth: "100%" }}
                  >
                    <Text component="span" truncate="end" maw={220}>
                      {song.title}
                    </Text>
                  </Button>
                ))}
              </Group>
            </Stack>
          )}

          <TextInput
            aria-label="Search songs"
            placeholder="Search songs..."
            value={search}
            disabled={disabled}
            onChange={(event) => setSearch(event.currentTarget.value)}
            onKeyDown={(event) => {
              if (
                event.key === "Enter"
                && onAssign
                && matchingSongs.length > 0
              ) {
                event.preventDefault();
                assign(matchingSongs[0]);
              }
            }}
          />
          <ScrollArea.Autosize
            mah={220}
            type="auto"
            offsetScrollbars="y"
            aria-label="Song search results"
          >
            <Stack gap={4}>
              {matchingSongs.map((song) => (
                <Button
                  key={song.id}
                  variant="subtle"
                  justify="flex-start"
                  fullWidth
                  disabled={disabled || !onAssign}
                  onClick={() => assign(song)}
                >
                  <Text component="span" truncate="end">{song.title}</Text>
                </Button>
              ))}
              {matchingSongs.length === 0 && (
                <Text size="sm" c="dimmed" ta="center" py="sm">
                  No songs found.
                </Text>
              )}
            </Stack>
          </ScrollArea.Autosize>
          <Switch
            label="Include abandoned and finished songs"
            checked={includeInactive}
            disabled={disabled}
            onChange={(event) => setIncludeInactive(event.currentTarget.checked)}
          />
        </Stack>
      </Paper>
    );
  }

  return (
    <Paper withBorder p="md">
      <Group grow gap="xs">
        {onCreate && (
          <Button variant="light" disabled={disabled} onClick={onCreate}>
            New
          </Button>
        )}
        <Button
          variant="light"
          disabled={disabled}
          onClick={() => setMode("choosing")}
        >
          Choose
        </Button>
        {onLeaveUnassigned && (
          <Button
            variant="light"
            disabled={disabled}
            onClick={() => run(onLeaveUnassigned, () => setMode("unallocated"))}
          >
            Unallocated
          </Button>
        )}
      </Group>
    </Paper>
  );
}

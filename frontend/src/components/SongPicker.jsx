import {
  Button,
  Divider,
  Group,
  Paper,
  Select,
  Stack,
  Switch,
  Text,
} from "@mantine/core";
import { useEffect, useMemo, useState } from "react";
import { songsRepository } from "../data/songsRepository";

const MAX_REMOVE_TITLE_LENGTH = 15;

function songStatus(song) {
  return song?.status ?? null;
}

function newestFirst(first, second) {
  return (
    new Date(second.created_at ?? 0) -
    new Date(first.created_at ?? 0)
  );
}

function truncateTitle(title) {
  if (title.length <= MAX_REMOVE_TITLE_LENGTH) {
    return title;
  }
  return `${title.slice(0, MAX_REMOVE_TITLE_LENGTH)}…`;
}

export default function SongPicker({
  sample,
  songs,
  busy = false,
  onAssign,
  onRemove,
  onCreate,
  onLeaveUnassigned,
}) {
  const [includeInactive, setIncludeInactive] = useState(false);
  const [possibleSongs, setPossibleSongs] = useState([]);
  useEffect(() => {
    if (!sample || sample.song) {
      setPossibleSongs([]);
      return;
    }
    const controller = new AbortController();
    songsRepository.possibleSongs(sample.id, { signal: controller.signal })
      .then((result) => setPossibleSongs(result.songs ?? []))
      .catch((error) => {
        if (error.name !== "AbortError") setPossibleSongs([]);
      });
    return () => controller.abort();
  }, [sample?.id, sample?.song?.id]);
  const availableSongs = useMemo(
    () => [...songs].sort(newestFirst),
    [songs]
  );
  const suggestedSongs = possibleSongs;
  const selectableSongs = useMemo(() =>
    availableSongs.filter((song) => {
      const status = songStatus(song);
      return includeInactive || !["Abandoned", "Finished"].includes(status);
    }),
    [availableSongs, includeInactive]
  );
  if (sample.song) {
    return (
      <Button
        color="red"
        variant="light"
        fullWidth
        disabled={busy}
        onClick={onRemove}
        title={`Remove from ${sample.song.title}`}
      >
        Remove from "{truncateTitle(sample.song.title)}"
      </Button>
    );
  }
  return (
    <Paper withBorder radius={0} p="md">
      <Stack gap="md">
        {suggestedSongs.length > 0 && (
          <Stack gap="xs">
            <Text size="sm" fw={600}>Assign to a song...</Text>
            <Group gap="xs" align="center">
              {suggestedSongs.map((song) => (
                <Button
                  key={song.id}
                  variant="light"
                  size="compact-sm"
                  radius={0}
                  disabled={busy}
                  onClick={() => onAssign(song)}
                  title={song.title}
                  style={{ flex: "0 1 auto", maxWidth: "100%" }}
                >
                  <Text component="span" size="sm" fw={600} truncate="end" style={{ maxWidth: 220 }}>
                    {song.title}
                  </Text>
                </Button>
              ))}
            </Group>
          </Stack>
        )}
        <Divider />
        <Select
          placeholder="Search for a song"
          searchable
          clearable
          disabled={busy}
          data={selectableSongs.map((song) => ({ value: String(song.id), label: song.title }))}
          onChange={(value) => {
            if (!value) return;
            const song = songs.find((item) => item.id === Number(value));
            if (song) onAssign(song);
          }}
        />
        <Switch
          label="Include abandoned and finished songs"
          checked={includeInactive}
          onChange={(event) => setIncludeInactive(event.currentTarget.checked)}
        />
        <Group grow>
          <Button variant="filled" disabled={busy} onClick={onCreate}>
            Create song
          </Button>
          {!sample.triaged_at && (
            <Button variant="light" disabled={busy} onClick={onLeaveUnassigned}>
              Unassigned
            </Button>
          )}
        </Group>
      </Stack>
    </Paper>
  );
}

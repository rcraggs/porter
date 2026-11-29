import {
  Badge,
  Button,
  Divider,
  Group,
  Paper,
  Select,
  Stack,
  Switch,
  Text,
} from "@mantine/core";
import { useMemo, useState } from "react";

const MAX_REMOVE_TITLE_LENGTH = 15;

function songStatus(song) {
  return (
    song.tags?.find(
      (tag) => tag.category === "Song Status"
    )?.name ?? null
  );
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
}) {
  const [includeInactive, setIncludeInactive] = useState(false);

  const availableSongs = useMemo(
    () => [...songs].sort(newestFirst),
    [songs]
  );

  const suggestedSongs = useMemo(() => {
    const current = availableSongs
      .filter((song) => songStatus(song) === "Current")
      .sort(newestFirst);

    const withoutStatus = availableSongs
      .filter((song) => songStatus(song) === null)
      .sort(newestFirst);

    return [...current, ...withoutStatus].slice(0, 6);
  }, [availableSongs]);

  const selectableSongs = useMemo(() => {
    return availableSongs.filter((song) => {
      const status = songStatus(song);

      if (
        !includeInactive &&
        (status === "Abandoned" || status === "Finished")
      ) {
        return false;
      }

      return true;
    });
  }, [availableSongs, includeInactive]);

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
    <Paper withBorder radius="md" p="md">
      <Stack gap="md">
        {suggestedSongs.length > 0 && (
          <Stack gap="xs">
            <Text size="sm" fw={600}>
              Suggested
            </Text>

            {suggestedSongs.map((song) => {
              const status = songStatus(song);

              return (
                <Button
                  key={song.id}
                  variant="light"
                  disabled={busy}
                  onClick={() => onAssign(song)}
                  styles={{
                    inner: {
                      width: "100%",
                      justifyContent: "space-between",
                    },
                    label: {
                      width: "100%",
                    },
                  }}
                >
                  <Group
                    justify="space-between"
                    wrap="nowrap"
                    w="100%"
                    gap="md"
                  >
                    <Text
                      component="span"
                      fw={600}
                      truncate="end"
                      style={{ flex: 1, minWidth: 0 }}
                    >
                      {song.title}
                    </Text>

                    <Badge
                      size="sm"
                      variant="light"
                      color={status ? "blue" : "gray"}
                      style={{ flexShrink: 0 }}
                    >
                      {status ?? "No status"}
                    </Badge>
                  </Group>
                </Button>
              );
            })}
          </Stack>
        )}

        <Divider />

        <Select
          label="All songs"
          placeholder="Search for a song"
          searchable
          clearable
          disabled={busy}
          data={selectableSongs.map((song) => ({
            value: String(song.id),
            label: song.title,
          }))}
          onChange={(value) => {
            if (!value) {
              return;
            }

            const song = songs.find(
              (item) => item.id === Number(value)
            );

            if (song) {
              onAssign(song);
            }
          }}
        />

        <Switch
          label="Include abandoned and finished songs"
          checked={includeInactive}
          onChange={(event) =>
            setIncludeInactive(event.currentTarget.checked)
          }
        />

        <Button
          variant="filled"
          disabled={busy}
          onClick={onCreate}
        >
          Create new song
        </Button>
      </Stack>
    </Paper>
  );
}

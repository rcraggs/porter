import {
  Badge,
  Button,
  Group,
  Progress,
  Stack,
  Text,
} from "@mantine/core";
import { useAudioSync } from "../context/AudioSyncContext";
import { useServerStatus } from "../context/ServerStatusContext";
import { useStorageStatus } from "../context/StorageStatusContext";
import { formatBytes } from "../data/storageManager";

function formatSyncTime(value) {
  if (!value) return "Never";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function OfflineStoragePanel() {
  const { serverAvailable } = useServerStatus();
  const storage = useStorageStatus();
  const audio = useAudioSync();
  const syncing = audio.state === "syncing";
  const progressValue = audio.progress?.total
    ? (audio.progress.completed / audio.progress.total) * 100
    : 0;

  const badge = {
    loading: ["Loading", "gray"],
    "not-synced": ["Not synced", "gray"],
    syncing: ["Syncing", "blue"],
    ready: ["Ready", "green"],
    incomplete: ["Incomplete", "yellow"],
    error: ["Error", "red"],
  }[audio.state] ?? ["Not synced", "gray"];

  return (
    <Stack gap="sm">
      <Group justify="space-between" align="center" gap="sm">
        <Text fw={600}>Offline storage</Text>
        <Group gap="xs">
          <Badge color={storage.persistent ? "green" : "yellow"} variant="light" size="sm">
            {storage.persistent ? "Persistent" : "Browser managed"}
          </Badge>
          <Badge color={badge[1]} variant="light" size="sm">
            {badge[0]}
          </Badge>
        </Group>
      </Group>

      <Group gap="xs" wrap="nowrap">
        {!storage.persistent && storage.supported && (
          <Button
            size="compact-sm"
            style={{ flex: 1 }}
            loading={storage.loading}
            onClick={storage.requestPersistence}
          >
            Protect
          </Button>
        )}
        <Button
          size="compact-sm"
          style={{ flex: 1 }}
          loading={syncing}
          disabled={!serverAvailable}
          onClick={() => audio.syncNow()}
        >
          {audio.state === "incomplete" ? "Retry sync" : "Sync"}
        </Button>
      </Group>

      {syncing && (
        <>
          <Progress value={progressValue} animated />
          <Text size="xs" c="dimmed">
            Downloading {audio.progress?.completed ?? 0} of {audio.progress?.total ?? 0}
          </Text>
        </>
      )}

      <Stack gap={2}>
        <Text size="sm" c="dimmed">
          {storage.usage === null ? "Local storage usage unavailable" : `${formatBytes(storage.usage)} stored locally`}
        </Text>
        <Text size="sm" c="dimmed">
          {audio.cachedCount ?? 0} of {audio.requiredCount ?? 0} samples cached
        </Text>
        <Text size="sm" c="dimmed">
          {formatBytes(audio.bytes ?? 0)} audio
        </Text>
        <Text size="sm" c="dimmed">
          Last sync: {formatSyncTime(audio.lastSuccessfulSync)}
        </Text>
      </Stack>

      {audio.failedCount > 0 && (
        <Text size="sm" c="red">
          {audio.failedCount} audio file{audio.failedCount === 1 ? "" : "s"} could not be cached.
        </Text>
      )}
      {audio.error && <Text size="sm" c="red">{audio.error}</Text>}
      {storage.error && <Text size="sm" c="red">{storage.error}</Text>}
      {!serverAvailable && (
        <Text size="xs" c="dimmed">Connect to the Song Ideas server to synchronise audio.</Text>
      )}
    </Stack>
  );
}

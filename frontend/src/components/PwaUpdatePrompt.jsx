import { Alert, Button, Group, Text } from "@mantine/core";
import { useRegisterSW } from "virtual:pwa-register/react";

export default function PwaUpdatePrompt() {
  const {
    needRefresh: [needRefresh, setNeedRefresh],
    updateServiceWorker,
  } = useRegisterSW();

  if (!needRefresh) return null;

  return (
    <Alert color="blue" title="Song Ideas update available" withCloseButton onClose={() => setNeedRefresh(false)}>
      <Group justify="space-between" align="center" gap="sm">
        <Text size="sm">Reload to use the latest version.</Text>
        <Button size="compact-sm" onClick={() => updateServiceWorker(true)}>
          Update
        </Button>
      </Group>
    </Alert>
  );
}

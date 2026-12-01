export function formatBytes(value) {
  if (!Number.isFinite(value) || value < 0) return "Unknown";
  if (value === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(
    Math.floor(Math.log(value) / Math.log(1024)),
    units.length - 1,
  );
  const amount = value / 1024 ** index;
  const digits = amount >= 100 || index === 0 ? 0 : amount >= 10 ? 1 : 2;
  return `${amount.toFixed(digits)} ${units[index]}`;
}

export function storageSupported() {
  return Boolean(navigator.storage);
}

export async function getStorageStatus() {
  if (!storageSupported()) {
    return {
      supported: false,
      persistent: false,
      usage: null,
      quota: null,
      usagePercent: null,
    };
  }

  const [persistent, estimate] = await Promise.all([
    navigator.storage.persisted?.().catch(() => false) ?? false,
    navigator.storage.estimate?.().catch(() => ({})) ?? {},
  ]);
  const usage = Number.isFinite(estimate.usage) ? estimate.usage : null;
  const quota = Number.isFinite(estimate.quota) ? estimate.quota : null;

  return {
    supported: true,
    persistent: Boolean(persistent),
    usage,
    quota,
    usagePercent:
      usage !== null && quota > 0 ? Math.min(100, (usage / quota) * 100) : null,
  };
}

export async function requestPersistentStorage() {
  if (!navigator.storage?.persist) return false;
  return navigator.storage.persist();
}

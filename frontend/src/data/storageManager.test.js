import { afterEach, describe, expect, it, vi } from "vitest";
import {
  formatBytes,
  getStorageStatus,
  requestPersistentStorage,
} from "./storageManager";

const originalStorage = navigator.storage;

afterEach(() => {
  vi.restoreAllMocks();
  Object.defineProperty(navigator, "storage", {
    configurable: true,
    value: originalStorage,
  });
});

describe("formatBytes", () => {
  it.each([
    [0, "0 B"],
    [1024, "1.00 KB"],
    [26 * 1024 * 1024, "26.0 MB"],
    [1024 ** 3, "1.00 GB"],
  ])("formats %s bytes", (value, expected) => {
    expect(formatBytes(value)).toBe(expected);
  });
});

describe("storageManager", () => {
  it("returns persistence and quota information", async () => {
    Object.defineProperty(navigator, "storage", {
      configurable: true,
      value: {
        persisted: vi.fn().mockResolvedValue(true),
        estimate: vi.fn().mockResolvedValue({ usage: 26_000_000, quota: 1_000_000_000 }),
      },
    });

    await expect(getStorageStatus()).resolves.toMatchObject({
      supported: true,
      persistent: true,
      usage: 26_000_000,
      quota: 1_000_000_000,
      usagePercent: 2.6,
    });
  });

  it("requests persistent storage", async () => {
    const persist = vi.fn().mockResolvedValue(true);
    Object.defineProperty(navigator, "storage", {
      configurable: true,
      value: { persist },
    });

    await expect(requestPersistentStorage()).resolves.toBe(true);
    expect(persist).toHaveBeenCalledOnce();
  });
});

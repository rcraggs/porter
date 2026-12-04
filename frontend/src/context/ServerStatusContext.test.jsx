import { createElement } from "react";
import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
  getMetadata: vi.fn(),
  setMetadata: vi.fn(),
}));

vi.mock("../data/api", () => ({
  checkServerHealth: mocks.checkServerHealth,
}));
vi.mock("../data/db", () => ({
  getMetadata: mocks.getMetadata,
  setMetadata: mocks.setMetadata,
}));

import {
  ServerStatusProvider,
  useServerStatus,
} from "./ServerStatusContext";

function Status() {
  const value = useServerStatus();
  return createElement(
    "output",
    null,
    `${value.status}:${value.normalisation.target_lufs}`,
  );
}

describe("ServerStatusProvider normalisation configuration", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    mocks.checkServerHealth.mockReset();
    mocks.getMetadata.mockReset().mockResolvedValue(null);
    mocks.setMetadata.mockReset().mockResolvedValue(undefined);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("updates polled config and retains the last value after a failure", async () => {
    mocks.checkServerHealth
      .mockResolvedValueOnce({
        status: "ok",
        normalisation: {
          target_lufs: -21,
          max_gain_db: 17,
          max_true_peak_dbtp: -1,
        },
      })
      .mockResolvedValueOnce({
        status: "ok",
        normalisation: {
          target_lufs: -18,
          max_gain_db: 12,
          max_true_peak_dbtp: -2,
        },
      })
      .mockRejectedValueOnce(new Error("offline"));

    render(
      createElement(
        ServerStatusProvider,
        null,
        createElement(Status),
      ),
    );

    await act(async () => {});
    expect(screen.getByText("online:-21")).toBeTruthy();

    await act(async () => {
      vi.advanceTimersByTime(15_000);
    });
    expect(screen.getByText("online:-18")).toBeTruthy();
    expect(mocks.setMetadata).toHaveBeenLastCalledWith(
      "normalisationConfig",
      {
        target_lufs: -18,
        max_gain_db: 12,
        max_true_peak_dbtp: -2,
      },
    );

    await act(async () => {
      vi.advanceTimersByTime(15_000);
    });
    expect(screen.getByText("offline:-18")).toBeTruthy();
  });
});

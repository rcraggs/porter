import { createElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../context/AudioSyncContext", () => ({
  useAudioSync: () => ({
    ensureAudioAvailable: vi.fn().mockResolvedValue(true),
  }),
}));

vi.mock("../context/ServerStatusContext", () => ({
  useServerStatus: () => ({
    normalisation: {
      target_lufs: -20,
      max_gain_db: 20,
      max_true_peak_dbtp: -1,
    },
  }),
}));

import {
  AudioPlayerProvider,
  useSamplePlayer,
} from "./useSamplePlayer";

function Harness() {
  const player = useSamplePlayer();
  return createElement(
    "div",
    null,
    createElement(
      "button",
      {
        onClick: () => player.playOrToggle({
          id: 1,
          loudness_lufs: -30,
          duration_seconds: 10,
          filename: "sample.wav",
          audio_version: "v1",
        }),
      },
      "Play",
    ),
    createElement(
      "button",
      { onClick: () => player.setNormalisationEnabled(false) },
      "Disable",
    ),
    createElement(
      "button",
      {
        onClick: () => player.stopAtRegionStart({
          id: 1,
          loudness_lufs: -30,
          duration_seconds: 10,
          preview_start_seconds: 3,
          preview_end_seconds: 7,
          filename: "sample.wav",
        }),
      },
      "Stop",
    ),
    createElement(
      "output",
      null,
      String(player.normalisationEnabled),
    ),
  );
}

describe("AudioPlayerProvider normalisation", () => {
  let ramps;

  beforeEach(() => {
    localStorage.clear();
    ramps = [];
    const gain = {
      value: 1,
      cancelScheduledValues: vi.fn(),
      setValueAtTime: vi.fn((value) => {
        gain.value = value;
      }),
      linearRampToValueAtTime: vi.fn((value) => {
        gain.value = value;
        ramps.push(value);
      }),
    };
    window.AudioContext = class {
      currentTime = 0;
      state = "running";
      destination = {};
      createMediaElementSource() {
        return { connect: vi.fn() };
      }
      createGain() {
        return { gain, connect: vi.fn() };
      }
      resume = vi.fn().mockResolvedValue(undefined);
    };
    HTMLMediaElement.prototype.load = vi.fn();
    HTMLMediaElement.prototype.play = vi.fn().mockResolvedValue(undefined);
    HTMLMediaElement.prototype.pause = vi.fn();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("changes real GainNode gain while audio is playing and persists preference", async () => {
    const view = render(createElement(AudioPlayerProvider, null, createElement(Harness)));

    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    await waitFor(() => expect(ramps.at(-1)).toBeCloseTo(10 ** (10 / 20)));

    fireEvent.click(screen.getByRole("button", { name: "Disable" }));
    await waitFor(() => expect(ramps.at(-1)).toBe(1));
    expect(localStorage.getItem("normalisationEnabled")).toBe("false");

    view.unmount();
    render(createElement(AudioPlayerProvider, null, createElement(Harness)));
    expect(screen.getByText("false")).toBeTruthy();
  });

  it("stops playback at the preview start without changing the region", async () => {
    render(createElement(AudioPlayerProvider, null, createElement(Harness)));

    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    await waitFor(() => expect(HTMLMediaElement.prototype.play).toHaveBeenCalled());
    const audio = document.querySelector("audio");
    audio.currentTime = 5;

    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    await waitFor(() => expect(audio.currentTime).toBe(3));
    expect(HTMLMediaElement.prototype.pause).toHaveBeenCalled();
  });
});

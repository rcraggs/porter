import { describe, expect, it, vi } from "vitest";
import {
  normalisationGainDb,
  normalisationLinearGain,
  applyGainSmoothly,
} from "./normalisation";

describe("playback normalisation", () => {
  const config = {
    target_lufs: -20,
    max_gain_db: 20,
    max_true_peak_dbtp: -1,
  };

  it("applies amplification and attenuation around the target", () => {
    expect(normalisationGainDb({ loudness_lufs: -35 }, config)).toBe(15);
    expect(normalisationGainDb({ loudness_lufs: -15 }, config)).toBe(-5);
    expect(normalisationLinearGain({ loudness_lufs: -30 }, config))
      .toBeCloseTo(10 ** (10 / 20));
  });

  it("limits positive gain and supports available true-peak measurements", () => {
    expect(normalisationGainDb({ loudness_lufs: -50 }, config)).toBe(20);
    expect(normalisationGainDb({
      loudness_lufs: -40,
      true_peak_dbtp: -18,
    }, config)).toBe(17);
  });

  it("uses unity gain when disabled or LUFS is missing or invalid", () => {
    expect(normalisationLinearGain({ loudness_lufs: -40 }, config, false))
      .toBe(1);
    expect(normalisationLinearGain({}, config)).toBe(1);
    expect(normalisationLinearGain({ loudness_lufs: Number.NaN }, config))
      .toBe(1);
  });

  it("ramps gain changes instead of snapping", () => {
    const gain = {
      value: 1,
      cancelScheduledValues: vi.fn(),
      setValueAtTime: vi.fn(),
      linearRampToValueAtTime: vi.fn(),
    };

    applyGainSmoothly({ gain }, { currentTime: 4 }, 2);

    expect(gain.cancelScheduledValues).toHaveBeenCalledWith(4);
    expect(gain.setValueAtTime).toHaveBeenCalledWith(1, 4);
    expect(gain.linearRampToValueAtTime).toHaveBeenCalledWith(2, 4.03);
  });
});

import { describe, expect, it } from "vitest";
import { calculateTapBpm, closestBpmOption } from "../audio/tapTempo";

describe("TapTempo", () => {
  it("calculates approximately 120 and 150 BPM from regular taps", () => {
    expect(calculateTapBpm([500, 500, 500])).toBe(120);
    expect(calculateTapBpm([400, 400, 400])).toBe(150);
  });

  it("uses the median recent intervals to resist an inaccurate tap", () => {
    expect(calculateTapBpm([500, 500, 1200, 500, 500])).toBe(120);
  });

  it("uses only the rolling recent interval window", () => {
    expect(calculateTapBpm([1200, 1200, 500, 500, 500, 500, 500, 500, 500]))
      .toBe(120);
  });

  it("chooses the closest available BPM option", () => {
    const options = [
      { value: "110" },
      { value: "120" },
      { value: "130" },
    ];
    expect(closestBpmOption(124, options)).toBe(120);
    expect(closestBpmOption(126, options)).toBe(130);
  });
});

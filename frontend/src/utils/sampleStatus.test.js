import { describe, expect, it } from "vitest";
import { splitVisibleSongSamples } from "./sampleStatus";

function sample(id, status) {
  return {
    id,
    tags: status
      ? [{ id: status, category: "Sample Status", name: status }]
      : [],
  };
}

describe("splitVisibleSongSamples", () => {
  it("separates Hidden and Redundant samples from the main song list", () => {
    const current = sample(1, "Pinned");
    const untagged = sample(2, null);
    const hidden = sample(3, "Hidden");
    const redundant = sample(4, "Redundant");

    expect(splitVisibleSongSamples([
      current,
      hidden,
      untagged,
      redundant,
    ])).toEqual({
      visible: [current, untagged],
      hidden: [hidden, redundant],
    });
  });
});

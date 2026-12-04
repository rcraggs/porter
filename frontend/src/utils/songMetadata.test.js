import { describe, expect, it } from "vitest";
import { samplesNeedSongMetadata } from "./songMetadata";

describe("samplesNeedSongMetadata", () => {
  const song = { bpm: 120, time_signature: "4/4" };

  it("returns false when every sample matches the song", () => {
    expect(samplesNeedSongMetadata(song, [
      { bpm: 120, time_signature: "4/4" },
      { bpm: 120.0, time_signature: "4/4" },
    ])).toBe(false);
  });

  it("returns true when any sample has a different BPM", () => {
    expect(samplesNeedSongMetadata(song, [
      { bpm: 120, time_signature: "4/4" },
      { bpm: 118.2, time_signature: "4/4" },
    ])).toBe(true);
  });

  it("returns true when any sample has a different time signature", () => {
    expect(samplesNeedSongMetadata(song, [
      { bpm: 120, time_signature: "4/4" },
      { bpm: 120, time_signature: "3/4" },
    ])).toBe(true);
  });

  it("checks only song metadata that can be applied", () => {
    expect(samplesNeedSongMetadata(
      { bpm: null, time_signature: "Unknown" },
      [{ bpm: 90, time_signature: "3/4" }],
    )).toBe(false);
  });
});

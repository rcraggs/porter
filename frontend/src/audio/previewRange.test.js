import { describe, expect, it } from "vitest";
import {
  effectivePreviewRange,
  normalisePreviewRange,
  previewDuration,
} from "./previewRange";

describe("normalisePreviewRange", () => {
  it("uses the complete duration for a normal range", () => {
    expect(normalisePreviewRange({ start: 0, end: 7.66, duration: 7.66 }))
      .toEqual([0, 7.66]);
  });

  it("clamps a negative start", () => {
    expect(normalisePreviewRange({ start: -2, end: 5, duration: 10 }))
      .toEqual([0, 5]);
  });

  it("never returns an end beyond duration", () => {
    expect(normalisePreviewRange({ start: 1, end: 7.661, duration: 7.66 }))
      .toEqual([1, 7.66]);
  });

  it("enforces the minimum preview length", () => {
    expect(normalisePreviewRange({ start: 4, end: 4.1, duration: 10 }))
      .toEqual([4, 4.25]);
  });

  it("moves a start at the end back by the minimum length", () => {
    expect(normalisePreviewRange({ start: 10, end: 10, duration: 10 }))
      .toEqual([9.75, 10]);
  });

  it("handles samples shorter than the minimum length", () => {
    expect(normalisePreviewRange({ start: 0.1, end: 0.2, duration: 0.2 }))
      .toEqual([0, 0.2]);
  });
});

describe("effectivePreviewRange", () => {
  it("uses explicit preview values", () => {
    expect(effectivePreviewRange({
      duration_seconds: 10,
      music_start_seconds: 2,
      preview_start_seconds: 3,
      preview_end_seconds: 8,
    })).toEqual([3, 8]);
  });

  it("falls back to music start and duration", () => {
    expect(effectivePreviewRange({
      duration_seconds: 10,
      music_start_seconds: 2,
      preview_start_seconds: null,
      preview_end_seconds: null,
    })).toEqual([2, 10]);
  });

  it("reports the effective preview duration", () => {
    expect(previewDuration({
      duration_seconds: 8,
      preview_start_seconds: 1.25,
      preview_end_seconds: 6.75,
    })).toBe(5.5);
  });
});

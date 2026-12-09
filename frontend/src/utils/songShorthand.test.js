import { describe, expect, it } from "vitest";
import {
  displaySampleTitle,
  shorthandName,
  splitSampleTitle,
} from "./songShorthand";

describe("song shorthand", () => {
  it("reads the shorthand from the song", () => {
    expect(shorthandName({ shorthand_name: "CHR" })).toBe("CHR");
  });

  it("prefixes assigned sample titles when enabled", () => {
    expect(displaySampleTitle({
      title: "Verse take",
      song: { shorthand_name: "VRS" },
    }, true)).toBe("VRS: Verse take");
  });

  it("does not prefix without a shorthand or when disabled", () => {
    expect(displaySampleTitle({
      title: "Verse take",
      song: { shorthand_name: null },
    }, true)).toBe("Verse take");
    expect(displaySampleTitle({
      title: "Verse take",
      song: { shorthand_name: "VRS" },
    }, false)).toBe("Verse take");
  });

  it("separates the shorthand for accent rendering", () => {
    expect(splitSampleTitle({
      title: "Verse take",
      song: { shorthand_name: "VRS" },
    }, true)).toEqual({
      shorthand: "VRS",
      title: "Verse take",
    });
  });
});

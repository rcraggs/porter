import { describe, expect, it } from "vitest";
import { effectivePreviewRange } from "./previewRange";
describe("effectivePreviewRange", () => {
  it("uses the full sample when no explicit range is saved", () => {
    expect(effectivePreviewRange({ duration_seconds: 12 })).toEqual([0, 12]);
  });
  it("uses a saved preview range", () => {
    expect(effectivePreviewRange({ duration_seconds: 12,
      preview_start_seconds: 2.5, preview_end_seconds: 8.75 })).toEqual([2.5, 8.75]);
  });
});

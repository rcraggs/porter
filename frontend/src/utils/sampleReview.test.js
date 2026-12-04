import { describe, expect, it, vi } from "vitest";
import { reanalyseSampleOnClose } from "./sampleReview";

describe("reanalyseSampleOnClose", () => {
  it("starts re-analysis without awaiting when loudness is missing", () => {
    const reanalyse = vi.fn(() => new Promise(() => {}));

    expect(reanalyseSampleOnClose(
      { id: 12, loudness_lufs: null },
      reanalyse,
    )).toBe(true);
    expect(reanalyse).toHaveBeenCalledWith(12);
  });

  it("does not re-analyse when loudness is current", () => {
    const reanalyse = vi.fn();

    expect(reanalyseSampleOnClose(
      { id: 12, loudness_lufs: -23.1 },
      reanalyse,
    )).toBe(false);
    expect(reanalyse).not.toHaveBeenCalled();
  });

  it("treats loudness missing from an older cached record as null", () => {
    const reanalyse = vi.fn();

    expect(reanalyseSampleOnClose({ id: 12 }, reanalyse)).toBe(true);
    expect(reanalyse).toHaveBeenCalledWith(12);
  });
});

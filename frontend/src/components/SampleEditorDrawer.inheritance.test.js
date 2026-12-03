import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const source = readFileSync(
  fileURLToPath(new URL("./SampleEditorDrawer.jsx", import.meta.url)),
  "utf8",
);

describe("SampleEditorDrawer inheritance controls", () => {
  it("offers independent song BPM and time-signature actions", () => {
    expect(source).toContain("Use song BPM");
    expect(source).toContain("Use song time signature");
    expect(source).toContain("{ bpm: true, timeSignature: false }");
    expect(source).toContain("{ bpm: false, timeSignature: true }");
  });

  it("shows controls only for known differing song values", () => {
    expect(source).toContain("sample.bpm !== sample.song.bpm");
    expect(source).toContain('sample.song.time_signature !== "Unknown"');
    expect(source).toContain("sample.time_signature !== sample.song.time_signature");
  });
});

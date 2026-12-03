import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
const read = (path) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), "utf8");
describe("single player", () => {
  it("mounts one provider", () => expect(read("../App.jsx")).toContain("<AudioPlayerProvider>"));
  it("removes page audio elements", () => {
    expect(read("../pages/SamplesPage.jsx")).not.toContain("<audio");
    expect(read("../pages/SongPage.jsx")).not.toContain("<audio");
  });
  it("does not use WaveSurfer for playback", () => {
    const source=read("../components/SamplePreviewEditor.jsx");
    expect(source).not.toContain("region.play(");
    expect(source).not.toContain("wave.play(");
    expect(source).toContain("player.playOrToggle(sample)");
  });
});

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
  it("uses preview boundaries in the shared player", () => {
    const source = read("../audio/useSamplePlayer.jsx");
    expect(source).toContain("rangeRef.current = effectivePreviewRange(sample)");
    expect(source).toContain("audio.currentTime < start");
  });
  it("uses stable page and arrangement navigation", () => {
    const songPage = read("../pages/SongPage.jsx");
    const arrangementPage = read("../pages/SongArrangementPage.jsx");
    expect(songPage).toContain('onClick={() => navigate("/")}');
    expect(songPage).toContain("IconReorder");
    expect(arrangementPage).toContain("onClick={() => navigate(`/songs/${songId}`)}");
    expect(arrangementPage).toContain("Show Hidden / Redundant");
  });
  it("refreshes nested sample song snapshots after song edits", () => {
    const songPage = read("../pages/SongPage.jsx");
    expect(songPage).toContain("setSamples((current) => current.map((sample)");
    expect(songPage).toContain("...updatedSong");
  });
});

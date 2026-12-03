import { beforeEach, describe, expect, it, vi } from "vitest";
vi.mock("./api", () => ({ request: vi.fn() }));
import { request } from "./api";
import { samplesRepository } from "./samplesRepository";

describe("samplesRepository.inheritSongMetadata", () => {
  beforeEach(() => request.mockReset());

  it("requests BPM inheritance without time signature", async () => {
    request.mockResolvedValue({ id: 12, bpm: 120 });
    await samplesRepository.inheritSongMetadata(12, {
      bpm: true,
      timeSignature: false,
    });
    expect(request).toHaveBeenCalledWith(
      "/api/samples/12/inherit-song-metadata",
      {
        method: "POST",
        body: { bpm: true, time_signature: false },
        signal: undefined,
      },
    );
  });

  it("requests time-signature inheritance without BPM", async () => {
    request.mockResolvedValue({ id: 12, time_signature: "3/4" });
    await samplesRepository.inheritSongMetadata(12, {
      bpm: false,
      timeSignature: true,
    });
    expect(request).toHaveBeenCalledWith(
      "/api/samples/12/inherit-song-metadata",
      {
        method: "POST",
        body: { bpm: false, time_signature: true },
        signal: undefined,
      },
    );
  });
});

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

describe("samplesRepository re-analysis", () => {
  beforeEach(() => request.mockReset());

  it("re-analyses one sample through the sample endpoint", async () => {
    request.mockResolvedValue({ sample: { id: 12 } });

    await samplesRepository.reanalyse(12);

    expect(request).toHaveBeenCalledWith(
      "/api/samples/12/reanalyse",
      { method: "POST", signal: undefined },
    );
  });

  it("confirms the current BPM without sending a changed value", async () => {
    request.mockResolvedValue({ id: 12, bpm: 41.2, bpm_source: "manual" });

    await samplesRepository.confirmBpm(12);

    expect(request).toHaveBeenCalledWith(
      "/api/samples/12/confirm-bpm",
      { method: "POST", signal: undefined },
    );
  });

  it("re-analyses the library through the bulk endpoint", async () => {
    request.mockResolvedValue({ total: 2 });

    await samplesRepository.reanalyseAll();

    expect(request).toHaveBeenCalledWith(
      "/api/samples/reanalyse",
      { method: "POST", signal: undefined },
    );
  });
});

import { MantineProvider } from "@mantine/core";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement, useState } from "react";
import { describe, expect, it, vi } from "vitest";
import SampleCard from "../components/SampleCard";
import { SampleReviewAction } from "../components/SampleEditorDrawer";
import {
  filterSamplesBySongTitle,
  filterSamplesByReview,
  SongTitleSearch,
} from "./SamplesPage";

const samples = [
  {
    id: 1,
    title: "Verse idea",
    filename: "verse-idea.wav",
    song: { title: "Midnight Drive" },
    reviewed: false,
  },
  {
    id: 2,
    title: null,
    filename: "daylight-take.m4a",
    song: { title: "Daylight" },
    reviewed: true,
  },
  {
    id: 3,
    title: "Loose riff",
    filename: "riff.wav",
    song: null,
    triaged_at: "2026-12-04T12:00:00+00:00",
  },
];

describe("filterSamplesBySongTitle", () => {
  it("returns all samples for an empty or whitespace-only search", () => {
    expect(filterSamplesBySongTitle(samples, "")).toBe(samples);
    expect(filterSamplesBySongTitle(samples, "   ")).toBe(samples);
  });

  it("matches song titles without regard to case or surrounding whitespace", () => {
    expect(filterSamplesBySongTitle(samples, "  NIGHT  ")).toEqual([
      samples[0],
    ]);
  });

  it("matches sample titles and filenames", () => {
    expect(filterSamplesBySongTitle(samples, "verse idea")).toEqual([
      samples[0],
    ]);
    expect(filterSamplesBySongTitle(samples, "DAYLIGHT-TAKE")).toEqual([
      samples[1],
    ]);
  });

  it("returns songless samples when their own text matches", () => {
    expect(filterSamplesBySongTitle(samples, "loose riff")).toEqual([
      samples[2],
    ]);
    expect(filterSamplesBySongTitle(samples, "missing")).toEqual([]);
  });
});

describe("filterSamplesByReview", () => {
  it("shows only reviewed samples", () => {
    expect(filterSamplesByReview(samples, "reviewed")).toEqual([
      samples[1],
      samples[2],
    ]);
  });

  it("shows only samples that have not been reviewed", () => {
    expect(filterSamplesByReview(samples, "not-reviewed")).toEqual([
      samples[0],
    ]);
  });

  it("returns all samples without a review filter", () => {
    expect(filterSamplesByReview(samples, "all")).toBe(samples);
  });
});

describe("SongTitleSearch", () => {
  it("accepts a search and clears it with the cross button", async () => {
    const user = userEvent.setup();

    function SearchHarness() {
      const [value, setValue] = useState("");
      return createElement(SongTitleSearch, {
        value,
        onChange: setValue,
      });
    }

    render(
      createElement(
        MantineProvider,
        null,
        createElement(SearchHarness),
      ),
    );

    const input = screen.getByRole("textbox", {
      name: "Search samples by song or sample title",
    });
    await user.type(input, "midnight");
    expect(input.value).toBe("midnight");

    await user.click(screen.getByRole("button", { name: "Clear song search" }));
    expect(input.value).toBe("");
    expect(screen.queryByRole("button", { name: "Clear song search" })).toBeNull();
  });
});

describe("review indicators", () => {
  it("shows the not-reviewed icon on sample cards", () => {
    const { rerender } = render(
      createElement(
        MantineProvider,
        null,
        createElement(SampleCard, {
          sample: samples[0],
          onPlay: vi.fn(),
          onOpen: vi.fn(),
        }),
      ),
    );

    expect(screen.getByLabelText("Not reviewed")).toBeTruthy();

    rerender(
      createElement(
        MantineProvider,
        null,
        createElement(SampleCard, {
          sample: samples[1],
          onPlay: vi.fn(),
          onOpen: vi.fn(),
        }),
      ),
    );

    expect(screen.queryByLabelText("Not reviewed")).toBeNull();
  });

  it("marks a sample reviewed from the drawer action", async () => {
    const user = userEvent.setup();
    const onUpdate = vi.fn().mockResolvedValue(undefined);
    const onReview = vi.fn();
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(SampleReviewAction, {
          sample: samples[0],
          saving: false,
          onUpdate,
          onReview,
        }),
      ),
    );

    await user.click(
      within(view.container).getByRole("button", {
        name: "Mark Verse idea as reviewed",
      }),
    );

    expect(onReview).toHaveBeenCalledOnce();
    expect(onUpdate).not.toHaveBeenCalled();
  });

  it("accepts the BPM before marking a sample reviewed", async () => {
    const user = userEvent.setup();
    const onUpdate = vi.fn().mockResolvedValue(undefined);
    const onReview = vi.fn().mockResolvedValue(undefined);
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(SampleReviewAction, {
          sample: { ...samples[0], bpm: 123.4 },
          saving: false,
          onUpdate,
          onReview,
        }),
      ),
    );

    await user.click(
      within(view.container).getByRole("button", {
        name: "Mark Verse idea as reviewed",
      }),
    );

    expect(onUpdate).toHaveBeenCalledWith(1, { bpm: 120 });
    expect(onReview).toHaveBeenCalledOnce();
    expect(onUpdate.mock.invocationCallOrder[0]).toBeLessThan(
      onReview.mock.invocationCallOrder[0],
    );
  });
});

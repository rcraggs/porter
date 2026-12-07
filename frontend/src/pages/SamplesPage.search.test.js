import { MantineProvider } from "@mantine/core";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement, useState } from "react";
import { describe, expect, it, vi } from "vitest";
import SampleCard from "../components/SampleCard";
import { hasValidLoudness } from "../components/SamplePreviewEditor";
import {
  AdvancedSampleActions,
  SampleReviewAction,
} from "../components/SampleEditorDrawer";
import {
  filterSamplesBySongTitle,
  filterSamplesByReview,
  DEFAULT_VISIBILITY,
  allSamplesVisible,
  noSamplesVisible,
  filterVisibleSampleGroups,
  groupSamples,
  readSamplesVisibility,
  replaceSampleCategoryTags,
  SampleVisibilityPopover,
  BulkReanalysisActions,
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

const visibilityGroups = groupSamples([
  { id: 1, song: { id: 1, status: "Current", title: "Current" } },
  { id: 2, song: { id: 2, status: "Finished", title: "Finished" } },
  { id: 3, song: { id: 3, status: null, title: "No status" } },
  { id: 4, song: null, allocation_status: null },
  { id: 5, song: null, allocation_status: "unallocated" },
]);

describe("Samples visibility", () => {
  it("uses the required defaults when no preference is saved", () => {
    localStorage.clear();
    expect(readSamplesVisibility()).toEqual(DEFAULT_VISIBILITY);
  });

  it("merges persisted values and ignores invalid JSON", () => {
    localStorage.setItem(
      "porter.samples.visibility.v1",
      JSON.stringify({ finished: true }),
    );
    expect(readSamplesVisibility()).toEqual({
      ...DEFAULT_VISIBILITY,
      finished: true,
    });
    localStorage.setItem("porter.samples.visibility.v1", "{bad");
    expect(readSamplesVisibility()).toEqual(DEFAULT_VISIBILITY);
  });

  it("filters each song status and the two non-song sections", () => {
    expect(
      filterVisibleSampleGroups(
        visibilityGroups,
        { ...DEFAULT_VISIBILITY },
        (items) => items,
      ).map((group) => group.key),
    ).toEqual(["song:1", "song:3", "inbox", "unassigned"]);

    expect(
      filterVisibleSampleGroups(
        visibilityGroups,
        {
          ...Object.fromEntries(
            Object.keys(DEFAULT_VISIBILITY).map((key) => [key, false]),
          ),
          finished: true,
          inbox: true,
        },
        (items) => items,
      ).map((group) => group.key),
    ).toEqual(["inbox", "song:2"]);
  });

  it("returns no groups when all sections are disabled and filters within visible groups", () => {
    const hiddenAll = Object.fromEntries(
      Object.keys(DEFAULT_VISIBILITY).map((key) => [key, false]),
    );
    expect(
      filterVisibleSampleGroups(visibilityGroups, hiddenAll, (items) => items),
    ).toEqual([]);

    expect(
      filterVisibleSampleGroups(
        visibilityGroups,
        DEFAULT_VISIBILITY,
        (items) => items.filter((sample) => sample.id === 4),
      ).map((group) => group.key),
    ).toEqual(["inbox"]);
  });

  it("hides status-muted song samples and reports their count", () => {
    const groups = groupSamples([
      {
        id: 1,
        song: { id: 1, status: "Current", title: "Song" },
        tags: [],
      },
      {
        id: 2,
        song: { id: 1, status: "Current", title: "Song" },
        tags: [{ id: 2, category: "Sample Status", name: "Hidden" }],
      },
      {
        id: 3,
        song: { id: 1, status: "Current", title: "Song" },
        tags: [{ id: 3, category: "Sample Status", name: "Redundant" }],
      },
    ]);

    const [group] = filterVisibleSampleGroups(
      groups,
      DEFAULT_VISIBILITY,
      (items) => items,
    );

    expect(group.samples.map((sample) => sample.id)).toEqual([1]);
    expect(group.hiddenCount).toBe(2);
  });

  it("persists checkbox changes and defines Show all", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      createElement(
        MantineProvider,
        null,
        createElement(SampleVisibilityPopover, {
          visibility: DEFAULT_VISIBILITY,
          onChange,
        }),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Show sections" }));
    await user.click(
      await screen.findByRole("checkbox", { name: "Finished" }),
    );
    expect(onChange).toHaveBeenLastCalledWith({
      ...DEFAULT_VISIBILITY,
      finished: true,
    });
    expect(JSON.parse(
      localStorage.getItem("porter.samples.visibility.v1"),
    ).finished).toBe(true);

    expect(allSamplesVisible()).toEqual(
      Object.fromEntries(
        Object.keys(DEFAULT_VISIBILITY).map((key) => [key, true]),
      ),
    );
    expect(noSamplesVisible()).toEqual(
      Object.fromEntries(
        Object.keys(DEFAULT_VISIBILITY).map((key) => [key, false]),
      ),
    );
  });
});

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

  describe("replaceSampleCategoryTags", () => {
    const category = {
      id: 5,
      name: "Purpose",
      color: "violet",
      tags: [
        { id: 50, name: "Verse" },
        { id: 51, name: "Chorus" },
      ],
    };

    it("adds authoritative category colours without changing other tags", () => {
      const existingTag = {
        id: 8,
        name: "Pinned",
        category: "Sample Status",
        color: "orange",
      };
      const result = replaceSampleCategoryTags(
        { id: 1, tags: [existingTag] },
        category,
        [50],
      );

      expect(result.tags).toEqual([
        existingTag,
        {
          id: 50,
          name: "Verse",
          category_id: 5,
          category: "Purpose",
          color: "violet",
        },
      ]);
    });

    it("uses the API response IDs to remove replaced category tags", () => {
      const sample = {
        id: 1,
        tags: [
          { id: 50, category: "Purpose", color: "violet" },
          { id: 51, category: "Purpose", color: "violet" },
        ],
      };

      const result = replaceSampleCategoryTags(sample, category, [51]);

      expect(result.tags.map((tag) => tag.id)).toEqual([51]);
      expect(result.tags[0].color).toBe("violet");
    });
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

  describe("hasValidLoudness", () => {
    it("hides the waveform indicator when loudness is cleared", () => {
      expect(hasValidLoudness({ loudness_lufs: -23.4 })).toBe(true);
      expect(hasValidLoudness({ loudness_lufs: null })).toBe(false);
      expect(hasValidLoudness({ loudness_lufs: undefined })).toBe(false);
    });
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

describe("AdvancedSampleActions", () => {
  it("places Re-analyse with the other advanced actions", async () => {
    const user = userEvent.setup();
    const onReanalyse = vi.fn();
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(AdvancedSampleActions, {
          sample: samples[0],
          saving: false,
          reanalysing: false,
          onDuplicate: vi.fn(),
          onReanalyse,
          onDelete: vi.fn(),
          onResetName: vi.fn(),
        }),
      ),
    );

    await user.click(
      within(view.container).getByRole("button", { name: "Advanced" }),
    );
    expect(await screen.findByRole("button", { name: "Delete" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Duplicate" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reset name" })).toBeTruthy();
    const reanalyse = within(view.container).getByRole("button", {
      name: "Re-analyse",
    });

    expect(reanalyse.getAttribute("style")).toContain(
      "--button-color: var(--mantine-color-blue-light-color)",
    );
    reanalyse.click();
    expect(onReanalyse).toHaveBeenCalledOnce();
  });

  it("prevents a second re-analysis while one is running", async () => {
    const user = userEvent.setup();
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(AdvancedSampleActions, {
          sample: samples[0],
          saving: false,
          reanalysing: true,
          onDuplicate: vi.fn(),
          onReanalyse: vi.fn(),
          onDelete: vi.fn(),
          onResetName: vi.fn(),
        }),
      ),
    );

    await user.click(
      within(view.container).getByRole("button", { name: "Advanced" }),
    );
    expect(
      within(view.container).getByRole("button", {
        name: "Re-analyse",
        hidden: true,
      }).disabled,
    ).toBe(true);
  });
});

describe("BulkReanalysisActions", () => {
  it("shows Tags and Re-analyse together and confirms the bulk action", async () => {
    const user = userEvent.setup();
    const onReanalyse = vi.fn().mockResolvedValue(true);
    const onManageTags = vi.fn();
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(BulkReanalysisActions, {
          sampleCount: 74,
          running: false,
          onManageTags,
          onReanalyse,
        }),
      ),
    );

    await user.click(within(view.container).getByRole("button", { name: "Tags" }));
    expect(onManageTags).toHaveBeenCalledOnce();

    await user.click(
      within(view.container).getByRole("button", { name: "Re-analyse" }),
    );
    expect(
      await screen.findByRole("heading", { name: "Re-analyse all samples?" }),
    ).toBeTruthy();
    expect(screen.getByText("74 samples will be analysed again.")).toBeTruthy();

    await user.click(
      within(screen.getByRole("dialog"))
        .getByRole("button", { name: "Re-analyse" }),
    );
    expect(onReanalyse).toHaveBeenCalledOnce();
  });

  it("prevents duplicate bulk submissions while running", () => {
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(BulkReanalysisActions, {
          sampleCount: 2,
          running: true,
          onManageTags: vi.fn(),
          onReanalyse: vi.fn(),
        }),
      ),
    );

    expect(
      within(view.container).getByRole("button", { name: "Re-analyse" })
        .disabled,
    ).toBe(true);
  });
});

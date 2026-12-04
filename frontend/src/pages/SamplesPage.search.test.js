import { MantineProvider } from "@mantine/core";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement, useState } from "react";
import { describe, expect, it } from "vitest";
import {
  filterSamplesBySongTitle,
  SongTitleSearch,
} from "./SamplesPage";

const samples = [
  {
    id: 1,
    title: "Verse idea",
    filename: "verse-idea.wav",
    song: { title: "Midnight Drive" },
  },
  {
    id: 2,
    title: null,
    filename: "daylight-take.m4a",
    song: { title: "Daylight" },
  },
  { id: 3, title: "Loose riff", filename: "riff.wav", song: null },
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

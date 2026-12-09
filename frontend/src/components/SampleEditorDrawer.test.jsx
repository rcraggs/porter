import { MantineProvider } from "@mantine/core";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import {
  SampleInformation,
  sampleBpmOptions,
} from "./SampleEditorDrawer";

const sample = {
  id: 1,
  filename: "demo.wav",
  title: "Demo",
  bpm: 120,
  beat_confidence: null,
  time_signature: "4/4",
  notes: "Initial note",
  song: { id: 4, title: "Song", bpm: 120 },
};

beforeAll(() => {
  global.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
});

function renderInformation(
  onUpdate = vi.fn(),
  onDiscardRequest = vi.fn(),
  sampleOverride = sample,
  extraProps = {},
) {
  return {
    onUpdate,
    onDiscardRequest,
    ...render(
      createElement(
        MantineProvider,
        null,
        createElement(SampleInformation, {
          sample: sampleOverride,
          saving: false,
          onUpdate,
          onDiscardRequest,
          onEditStateChange: vi.fn(),
          ...extraProps,
        }),
      ),
    ),
  };
}

describe("SampleInformation", () => {
  it("clears the sample title from inside the title text field", async () => {
    const user = userEvent.setup();
    const view = renderInformation();

    await user.click(
      within(view.container).getByRole("button", {
        name: "Edit sample information",
      }),
    );
    await user.click(
      within(view.container).getByRole("button", {
        name: "Clear sample title",
      }),
    );

    expect(
      within(view.container).getByRole("textbox", { name: "Title" }).value,
    ).toBe("");
  });

  it("opens in view mode and hides empty notes", () => {
    const view = renderInformation(vi.fn(), vi.fn(), {
      ...sample,
      notes: null,
      created_at: "2026-01-02T12:00:00Z",
      duration_seconds: 90,
      preview_start_seconds: 10,
      preview_end_seconds: 40,
    });

    expect(within(view.container).getByText("Demo")).toBeTruthy();
    expect(within(view.container).getByRole("button", {
      name: "Edit sample information",
    })).toBeTruthy();
    expect(within(view.container).queryByRole("textbox", { name: "Title" })).toBeNull();
    expect(within(view.container).queryByText("Initial note")).toBeNull();
    expect(within(view.container).getByText(/Created: .* Duration: 30s \(1:30 total\)/))
      .toBeTruthy();
  });

  it("keeps edits local and sends one combined PATCH on save", async () => {
    const user = userEvent.setup();
    const onUpdate = vi.fn().mockResolvedValue({ ...sample });
    const view = renderInformation(onUpdate);

    await user.click(
      within(view.container).getByRole("button", { name: "Edit sample information" }),
    );
    expect(within(view.container).queryByText(/Created: .* Duration:/)).toBeNull();
    await user.clear(within(view.container).getByRole("textbox", { name: "Title" }));
    await user.type(within(view.container).getByRole("textbox", { name: "Title" }), "Revised");
    await user.clear(within(view.container).getByRole("textbox", { name: "Notes" }));
    await user.type(within(view.container).getByRole("textbox", { name: "Notes" }), "Changed");
    expect(onUpdate).not.toHaveBeenCalled();

    await user.click(
      within(view.container).getByRole("button", { name: "Save sample information" }),
    );

    expect(onUpdate).toHaveBeenCalledOnce();
    expect(onUpdate).toHaveBeenCalledWith(1, {
      title: "Revised",
      notes: "Changed",
    });

  });

  it("offers no BPM and marks the song BPM in edit mode", () => {
    const options = sampleBpmOptions(115.38, 120);
    expect(options[0]).toEqual({ value: "none", label: "--" });
    expect(options).toContainEqual({ value: "115.38", label: "115.38" });
    expect(options).toContainEqual({ value: "120", label: "120 ★" });
  });

  it("shows one close control and passes rounded metadata upward", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const onUpdateSong = vi.fn();
    const view = renderInformation(
      vi.fn(),
      vi.fn(),
      { ...sample, bpm: 126.4 },
      { onClose, onUpdateSong, onReview: vi.fn() },
    );

    expect(within(view.container).getAllByRole(
      "button",
      { name: "Close sample editor" },
    )).toHaveLength(1);

    const button = within(view.container).getByRole("button", {
      name: "Make Song inherit BPM and time signature",
    });
    await user.click(button);
    expect(onUpdateSong).toHaveBeenCalledWith(4, {
      bpm: 130,
      time_signature: "4/4",
    });
    await user.click(
      within(view.container).getByRole("button", {
        name: "Edit sample information",
      }),
    );
    expect(within(view.container).getAllByRole(
      "button",
      { name: "Cancel sample information editing" },
    )).toHaveLength(1);
  });

  it("requests discard before cancelling dirty edits", async () => {
    const user = userEvent.setup();
    const onDiscardRequest = vi.fn();
    const view = renderInformation(vi.fn(), onDiscardRequest);

    await user.click(
      within(view.container).getByRole("button", { name: "Edit sample information" }),
    );
    await user.clear(within(view.container).getByRole("textbox", { name: "Title" }));
    await user.type(within(view.container).getByRole("textbox", { name: "Title" }), "Dirty");
    await user.click(
      within(view.container).getByRole("button", {
        name: "Cancel sample information editing",
      }),
    );

    expect(onDiscardRequest).toHaveBeenCalledOnce();
    expect(within(view.container).getByRole("textbox", { name: "Title" }).value).toBe("Dirty");
  });

  it("preserves the draft after a failed save", async () => {
    const user = userEvent.setup();
    const onUpdate = vi.fn().mockRejectedValue(new Error("Save failed"));
    const view = renderInformation(onUpdate);

    await user.click(
      within(view.container).getByRole("button", { name: "Edit sample information" }),
    );
    const title = within(view.container).getByRole("textbox", { name: "Title" });
    fireEvent.change(title, { target: { value: "Retry me" } });
    await user.click(
      within(view.container).getByRole("button", { name: "Save sample information" }),
    );

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(within(view.container).getByRole("textbox", { name: "Title" }).value).toBe("Retry me");
  });
});

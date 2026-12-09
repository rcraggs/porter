import { MantineProvider } from "@mantine/core";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { ArrangementSample } from "./SongArrangementPage";

vi.mock("../components/SamplePreviewEditor", () => ({
  default: () => null,
}));

vi.mock("../components/TagWall", () => ({
  default: () => null,
}));

beforeAll(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("ArrangementSample", () => {
  it("clears the sample title from inside the title text field", async () => {
    const user = userEvent.setup();
    const view = render(
      <MantineProvider>
        <ArrangementSample
          sample={{
            id: 1,
            title: "Verse take",
            filename: "verse.wav",
            notes: "",
            tags: [],
          }}
          categories={[]}
          saving={false}
          canMoveUp
          canMoveDown
          onMoveUp={vi.fn()}
          onMoveDown={vi.fn()}
          onDuplicate={vi.fn()}
          onUpdate={vi.fn()}
          onTagsChange={vi.fn()}
        />
      </MantineProvider>,
    );

    await user.click(
      within(view.container).getByRole("button", {
        name: "Clear title for Verse take",
      }),
    );

    expect(
      screen.getByRole("textbox", { name: "Title for Verse take" }).value,
    ).toBe("");
  });
});

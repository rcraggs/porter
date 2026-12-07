import { MantineProvider } from "@mantine/core";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import SongEditorDrawer from "./SongEditorDrawer";

vi.mock("./TagWall", () => ({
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

function renderDrawer(props = {}) {
  return render(
    <MantineProvider>
      <SongEditorDrawer
        song={{
          id: 1,
          title: "Test Song",
          notes: "",
          bpm: null,
          time_signature: "Unknown",
          status: null,
          created_at: "2026-01-01",
        }}
        opened
        categories={[]}
        saving={false}
        onClose={vi.fn()}
        onUpdate={vi.fn()}
        onTagsChange={vi.fn()}
        onDelete={vi.fn()}
        {...props}
      />
    </MantineProvider>,
  );
}

describe("SongEditorDrawer", () => {
  it("applies a tapped BPM through the song update callback", async () => {
    const user = userEvent.setup();
    const now = vi.spyOn(performance, "now")
      .mockReturnValue(1000);
    const onUpdate = vi.fn();
    renderDrawer({ onUpdate });

    await user.click(screen.getByRole("button", { name: "Tap tempo" }));
    now.mockReturnValue(1500);
    await user.click(screen.getByRole("button", { name: "Tap tempo" }));

    const save = screen.getByRole("button", { name: "Save tapped BPM" });
    await user.click(save);

    expect(onUpdate).toHaveBeenCalledWith(1, { bpm: 120 });
    now.mockRestore();
  });
});

import { MantineProvider } from "@mantine/core";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { songsRepository } from "../data/songsRepository";
import SongPicker from "./SongPicker";

vi.mock("../data/songsRepository", () => ({
  songsRepository: {
    possibleSongs: vi.fn(),
  },
}));

const songs = [
  { id: 1, title: "New Anthem", status: "Current", created_at: "2026-01-02" },
  { id: 2, title: "Old Ballad", status: "Finished", created_at: "2026-01-03" },
  { id: 3, title: "Another Anthem", status: "Current", created_at: "2026-01-01" },
];

beforeAll(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
});

function renderPicker(props = {}) {
  return render(
    <MantineProvider>
      <SongPicker
        sample={{ id: 10, song: null, triaged_at: null }}
        songs={songs}
        onAssign={vi.fn()}
        onRemove={vi.fn()}
        onCreate={vi.fn()}
        onLeaveUnassigned={vi.fn()}
        onReturnToInbox={vi.fn()}
        {...props}
      />
    </MantineProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("SongPicker", () => {
  it("supports no-song to choosing, closing, and assignment transitions", async () => {
    const user = userEvent.setup();
    songsRepository.possibleSongs.mockResolvedValue({
      songs: [{ id: 1, title: "New Anthem" }],
    });
    const onAssign = vi.fn().mockResolvedValue({});
    renderPicker({ onAssign });

    await user.click(screen.getByRole("button", { name: "Choose" }));
    expect(screen.getByText("Suggested songs")).toBeTruthy();
    expect((await screen.findAllByRole("button", { name: "New Anthem" })).length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "Close song chooser" }));
    expect(screen.getByRole("button", { name: "Choose" })).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Choose" }));
    const suggested = (await screen.findAllByRole("button", { name: "New Anthem" }))[0];
    await user.click(suggested);

    expect(onAssign).toHaveBeenCalledWith({ id: 1, title: "New Anthem" });
    expect(screen.getByText("New Anthem")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove from New Anthem" })).toBeTruthy();
  });

  it("filters inline search case-insensitively and toggles inactive songs", async () => {
    const user = userEvent.setup();
    songsRepository.possibleSongs.mockResolvedValue({ songs: [] });
    const view = renderPicker();

    await user.click(screen.getByRole("button", { name: "Choose" }));
    const search = screen.getByRole("textbox", { name: "Search songs" });
    await user.type(search, "anthem");
    expect(view.queryByRole("button", { name: "Old Ballad" })).toBeNull();
    expect(view.queryByRole("button", { name: "Another Anthem" })).not.toBeNull();

    await user.clear(search);
    expect(view.queryByRole("button", { name: "Old Ballad" })).toBeNull();
    await user.click(screen.getByRole("switch", {
      name: "Include abandoned and finished songs",
    }));
    expect(view.getByRole("button", { name: "Old Ballad" })).toBeTruthy();
  });

  it("marks a sample unallocated and can return it to Inbox", async () => {
    const user = userEvent.setup();
    songsRepository.possibleSongs.mockResolvedValue({ songs: [] });
    const onLeaveUnassigned = vi.fn().mockResolvedValue({});
    const onReturnToInbox = vi.fn().mockResolvedValue({});
    renderPicker({ onLeaveUnassigned, onReturnToInbox });

    await user.click(screen.getByRole("button", { name: "Unallocated" }));
    expect(onLeaveUnassigned).toHaveBeenCalledOnce();
    expect(screen.getByText("Unallocated")).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Return sample to Inbox" }));
    expect(onReturnToInbox).toHaveBeenCalledOnce();
    expect(screen.getByRole("button", { name: "Choose" })).toBeTruthy();
  });

  it("renders assigned and persisted unallocated states", async () => {
    songsRepository.possibleSongs.mockResolvedValue({ songs: [] });
    const { rerender } = renderPicker({
      sample: { id: 10, song: songs[0], allocation_status: "unallocated" },
    });
    expect(screen.getByRole("button", { name: "Remove from New Anthem" })).toBeTruthy();

    rerender(
      <MantineProvider>
        <SongPicker
          sample={{ id: 10, song: null, allocation_status: "unallocated" }}
          songs={songs}
          onReturnToInbox={vi.fn()}
        />
      </MantineProvider>,
    );
    await waitFor(() => {
      expect(screen.getByText("Unallocated")).toBeTruthy();
    });
  });

  it("returns assigned and newly created songs to the parent workflows", async () => {
    const user = userEvent.setup();
    const onRemove = vi.fn().mockResolvedValue({});
    const onCreate = vi.fn().mockResolvedValue({});
    const { rerender } = renderPicker({
      sample: { id: 10, song: songs[0], triaged_at: null },
      onRemove,
    });

    await user.click(screen.getByRole("button", { name: "Remove from New Anthem" }));
    expect(onRemove).toHaveBeenCalledOnce();
    expect(screen.getByRole("button", { name: "Choose" })).toBeTruthy();

    rerender(
      <MantineProvider>
        <SongPicker
          sample={{ id: 11, song: null, triaged_at: null }}
          songs={songs}
          onCreate={onCreate}
        />
      </MantineProvider>,
    );
    await user.click(screen.getByRole("button", { name: "New" }));
    expect(onCreate).toHaveBeenCalledOnce();
  });
});

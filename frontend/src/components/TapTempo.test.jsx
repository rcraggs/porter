import { MantineProvider } from "@mantine/core";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";
import { describe, expect, it, vi } from "vitest";
import { calculateTapBpm, closestBpmOption } from "../audio/tapTempo";
import TapTempo from "./TapTempo";

describe("TapTempo", () => {
  it("calculates approximately 120 and 150 BPM from regular taps", () => {
    expect(calculateTapBpm([500, 500, 500])).toBe(120);
    expect(calculateTapBpm([400, 400, 400])).toBe(150);
  });

  it("uses the median recent intervals to resist an inaccurate tap", () => {
    expect(calculateTapBpm([500, 500, 1200, 500, 500])).toBe(120);
  });

  it("uses only the rolling recent interval window", () => {
    expect(calculateTapBpm([1200, 1200, 500, 500, 500, 500, 500, 500, 500]))
      .toBe(120);
  });

  it("chooses the closest available BPM option", () => {
    const options = [
      { value: "110" },
      { value: "120" },
      { value: "130" },
    ];
    expect(closestBpmOption(124, options)).toBe(120);
    expect(closestBpmOption(126, options)).toBe(130);
  });

  it("reveals reset and apply only after tapping, then resets after apply", async () => {
    const user = userEvent.setup();
    const now = vi.spyOn(performance, "now")
      .mockReturnValueOnce(1000)
      .mockReturnValueOnce(1500);
    const onApply = vi.fn();
    const onActiveChange = vi.fn();
    const view = render(
      createElement(
        MantineProvider,
        null,
        createElement(TapTempo, {
          options: [{ value: "120" }],
          onApply,
          onActiveChange,
        }),
      ),
    );

    expect(view.queryByRole("button", { name: "Reset tap tempo" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Tap tempo" }));
    expect(onActiveChange).toHaveBeenCalledWith(true);
    await user.click(screen.getByRole("button", { name: "Tap tempo" }));

    const apply = within(view.container).getByRole("button", {
      name: "Apply tapped BPM",
    });
    expect(apply.disabled).toBe(false);
    await user.click(apply);

    expect(onApply).toHaveBeenCalledWith(120);
    expect(onActiveChange).toHaveBeenLastCalledWith(false);
    expect(view.queryByRole("button", { name: "Reset tap tempo" })).toBeNull();
    now.mockRestore();
  });
});

/** KI-072: модалка лимита — Escape, focus trap, возврат фокуса. */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getUsage } from "../api";
import { UsageBadge } from "./UsageBadge";

vi.mock("../api", () => ({
  getUsage: vi.fn(),
  createCheckoutSession: vi.fn(),
}));

const USAGE = {
  tier: "free" as const,
  used_tokens: 10,
  limit_tokens: 50_000,
  remaining_tokens: 49_990,
  reset_at: 0,
  enabled: true,
};

beforeEach(() => {
  vi.mocked(getUsage).mockResolvedValue(USAGE);
});

describe("UsageBadge keyboard (KI-072)", () => {
  it("открывает диалог, ставит фокус на «Закрыть» и возвращает его", async () => {
    render(<UsageBadge />);
    const trigger = await screen.findByTestId("usage-badge");
    fireEvent.click(trigger);
    const dialog = await screen.findByRole("dialog");
    const close = screen.getByRole("button", { name: "Закрыть" });
    await waitFor(() => expect(close).toHaveFocus());

    fireEvent.keyDown(dialog, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(trigger).toHaveFocus();
  });

  it("Tab с последнего элемента уводит фокус на первый", async () => {
    render(<UsageBadge />);
    fireEvent.click(await screen.findByTestId("usage-badge"));
    const dialog = await screen.findByRole("dialog");
    const close = screen.getByRole("button", { name: "Закрыть" });
    close.focus();
    fireEvent.keyDown(dialog, { key: "Tab" });
    expect(screen.getByRole("button", { name: /Оформить|Upgrade/ })).toHaveFocus();
  });
});

/** KI-072: меню профиля — стрелки, Home/End, Escape и возврат фокуса. */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";

import { useAuthStore } from "../stores/authStore";
import type { AuthUser } from "../types";
import { ProfileMenu } from "./ProfileMenu";

vi.mock("../api", () => ({
  logoutUser: vi.fn(),
  logoutAllUser: vi.fn(),
}));

const USER: AuthUser = {
  id: 1,
  email: "user@example.com",
  level: "club",
  role: "user",
  tier: "free",
  is_active: true,
  is_verified: true,
  created_at: "2026-01-01T00:00:00Z",
};

beforeAll(() => {
  useAuthStore
    .getState()
    .setSession(
      { access_token: "token", token_type: "bearer", expires_in: 900 },
      USER,
    );
});

describe("ProfileMenu keyboard (KI-072)", () => {
  it("открывается стрелкой вниз и циклически ходит по пунктам", async () => {
    render(
      <MemoryRouter>
        <ProfileMenu />
      </MemoryRouter>,
    );
    const trigger = screen.getByRole("button", { expanded: false });
    fireEvent.keyDown(trigger, { key: "ArrowDown" });
    const menu = await screen.findByRole("menu");
    const items = screen.getAllByRole("menuitem");
    await waitFor(() => expect(items[0]).toHaveFocus());

    fireEvent.keyDown(menu, { key: "ArrowDown" });
    expect(items[1]).toHaveFocus();
    fireEvent.keyDown(menu, { key: "End" });
    expect(items[2]).toHaveFocus();
    fireEvent.keyDown(menu, { key: "ArrowDown" });
    expect(items[0]).toHaveFocus();
  });

  it("Escape закрывает меню и возвращает фокус на триггер", async () => {
    render(
      <MemoryRouter>
        <ProfileMenu />
      </MemoryRouter>,
    );
    const trigger = screen.getByRole("button", { expanded: false });
    fireEvent.click(trigger);
    const menu = await screen.findByRole("menu");
    fireEvent.keyDown(menu, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());
    expect(trigger).toHaveFocus();
  });
});

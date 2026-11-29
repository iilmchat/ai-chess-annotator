/** KI-074: страница успешной оплаты — обновление тарифа по профилю. */

import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getMe } from "../api";
import { useAuthStore } from "../stores/authStore";
import type { AuthUser } from "../types";
import BillingSuccessPage from "./BillingSuccessPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, getMe: vi.fn() };
});

const PRO_USER: AuthUser = {
  id: 1,
  email: "user@example.com",
  level: "club",
  role: "user",
  tier: "pro",
  is_active: true,
  is_verified: true,
  created_at: "2026-01-01T00:00:00Z",
};

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/billing/success"]}>
      <BillingSuccessPage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  useAuthStore.setState({
    accessToken: null,
    user: null,
    isAuthenticated: false,
    initializing: false,
  });
});

describe("BillingSuccessPage", () => {
  it("показывает подтверждение оплаты и подтягивает Pro-тариф", async () => {
    vi.mocked(getMe).mockResolvedValue(PRO_USER);
    renderPage();

    expect(
      screen.getByRole("heading", { name: "Подписка оформлена" }),
    ).toBeInTheDocument();
    expect(await screen.findByTestId("billing-success-tier")).toHaveTextContent(
      "Текущий тариф: Pro",
    );
    expect(useAuthStore.getState().user?.tier).toBe("pro");
  });

  it("без сессии страница остаётся доступной без данных о тарифе", async () => {
    vi.mocked(getMe).mockRejectedValue(new Error("unauthorized"));
    renderPage();

    expect(
      screen.getByRole("link", { name: "Моя подписка" }),
    ).toHaveAttribute("href", "/profile");
    expect(screen.queryByTestId("billing-success-tier")).toBeNull();
  });
});

/** KI-074: AuthGate — bootstrap, аноним, подтверждение email и загрузка профиля. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, getMe } from "../api";
import { useAuthStore } from "../stores/authStore";
import type { AuthUser } from "../types";
import { AuthGate } from "./AuthGate";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, getMe: vi.fn() };
});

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

const UNVERIFIED: AuthUser = { ...USER, is_verified: false };

function renderGate(props: { allowUnverified?: boolean } = {}) {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route path="/login" element={<div>login-route</div>} />
        <Route
          path="/"
          element={
            <AuthGate {...props}>
              <div>private-content</div>
            </AuthGate>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

function setAuth(partial: {
  accessToken?: string | null;
  user?: AuthUser | null;
  initializing?: boolean;
}) {
  useAuthStore.setState({
    accessToken: null,
    user: null,
    isAuthenticated: false,
    initializing: false,
    ...partial,
  });
}

beforeEach(() => {
  setAuth({});
});

describe("AuthGate", () => {
  it("показывает загрузку, пока идёт bootstrap", () => {
    setAuth({ initializing: true });
    renderGate();
    expect(screen.getByText("Загрузка…")).toBeInTheDocument();
    expect(screen.queryByText("private-content")).toBeNull();
  });

  it("анонимного пользователя перенаправляет на /login", () => {
    renderGate();
    expect(screen.getByText("login-route")).toBeInTheDocument();
  });

  it("с подтверждённым профилем рендерит приватное содержимое", () => {
    setAuth({ accessToken: "tok-verified", user: USER });
    renderGate();
    expect(screen.getByText("private-content")).toBeInTheDocument();
    expect(getMe).not.toHaveBeenCalled();
  });

  it("неподтверждённый email показывает экран подтверждения", () => {
    setAuth({ accessToken: "tok-unverified", user: UNVERIFIED });
    renderGate();
    expect(
      screen.getByRole("heading", { name: "Подтвердите email" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/user@example\.com/)).toBeInTheDocument();
    expect(screen.queryByText("private-content")).toBeNull();
  });

  it("allowUnverified пропускает неподтверждённого пользователя", () => {
    setAuth({ accessToken: "tok-allow", user: UNVERIFIED });
    renderGate({ allowUnverified: true });
    expect(screen.getByText("private-content")).toBeInTheDocument();
  });

  it("повторная проверка подтверждения открывает приватный маршрут", async () => {
    vi.mocked(getMe).mockResolvedValue(USER);
    setAuth({ accessToken: "tok-refresh-ok", user: UNVERIFIED });
    renderGate();

    await userEvent.click(
      screen.getByRole("button", { name: "Я подтвердил(а) — проверить снова" }),
    );
    expect(await screen.findByText("private-content")).toBeInTheDocument();
  });

  it("ошибка проверки подтверждения показывается в баннере", async () => {
    vi.mocked(getMe).mockRejectedValue(new Error("network"));
    setAuth({ accessToken: "tok-refresh-fail", user: UNVERIFIED });
    renderGate();

    await userEvent.click(
      screen.getByRole("button", { name: "Я подтвердил(а) — проверить снова" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("network");
  });

  it("401 при проверке подтверждения сбрасывает сессию", async () => {
    vi.mocked(getMe).mockRejectedValue(
      new ApiError("unauthorized", 401, "unauthorized"),
    );
    setAuth({ accessToken: "tok-refresh-401", user: UNVERIFIED });
    renderGate();

    await userEvent.click(
      screen.getByRole("button", { name: "Я подтвердил(а) — проверить снова" }),
    );
    expect(await screen.findByText("login-route")).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBeNull();
  });

  it("кнопка «Выйти» на экране подтверждения ведёт на /login", async () => {
    setAuth({ accessToken: "tok-logout", user: UNVERIFIED });
    renderGate();

    await userEvent.click(screen.getByRole("button", { name: "Выйти" }));
    expect(screen.getByText("login-route")).toBeInTheDocument();
  });

  it("восстанавливает профиль по access-токену", async () => {
    vi.mocked(getMe).mockResolvedValue(USER);
    setAuth({ accessToken: "tok-bootstrap" });
    renderGate();

    expect(await screen.findByText("private-content")).toBeInTheDocument();
    expect(getMe).toHaveBeenCalledTimes(1);
  });

  it("ошибка загрузки профиля показывает retry и повторяет запрос", async () => {
    vi.mocked(getMe)
      .mockRejectedValueOnce(new Error("profile failed"))
      .mockResolvedValueOnce(USER);
    setAuth({ accessToken: "tok-retry" });
    renderGate();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "profile failed",
    );
    await userEvent.click(screen.getByRole("button", { name: "Повторить" }));
    expect(await screen.findByText("private-content")).toBeInTheDocument();
    expect(getMe).toHaveBeenCalledTimes(2);
  });

  it("401 при загрузке профиля очищает сессию и ведёт на /login", async () => {
    vi.mocked(getMe).mockRejectedValue(
      new ApiError("unauthorized", 401, "unauthorized"),
    );
    setAuth({ accessToken: "tok-bootstrap-401" });
    renderGate();

    expect(await screen.findByText("login-route")).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBeNull();
  });
});

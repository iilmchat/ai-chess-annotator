/** KI-074: подтверждение email — pending/success/error и обновление профиля. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, getMe, verifyEmail } from "../api";
import { useAuthStore } from "../stores/authStore";
import type { AuthUser } from "../types";
import VerifyEmailPage from "./VerifyEmailPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, getMe: vi.fn(), verifyEmail: vi.fn() };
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

function renderPage(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Routes>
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

describe("VerifyEmailPage", () => {
  it("без токена показывает ошибку ссылки", () => {
    renderPage("/verify-email");
    expect(
      screen.getByText("Не удалось подтвердить email"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("В ссылке нет токена. Откройте ссылку из письма целиком."),
    ).toBeInTheDocument();
    expect(verifyEmail).not.toHaveBeenCalled();
  });

  it("показывает проверку, пока запрос не завершён", () => {
    vi.mocked(verifyEmail).mockReturnValue(
      new Promise(() => undefined) as never,
    );
    renderPage("/verify-email?token=pending-token");
    expect(screen.getByText("Идёт проверка…")).toBeInTheDocument();
  });

  it("успешно подтверждает email без активной сессии", async () => {
    vi.mocked(verifyEmail).mockResolvedValue({
      email: "user@example.com",
      is_verified: true,
    });
    renderPage("/verify-email?token=anon-token");

    expect(
      await screen.findByText("Email успешно подтвержден!"),
    ).toBeInTheDocument();
    expect(verifyEmail).toHaveBeenCalledWith("anon-token");
    expect(getMe).not.toHaveBeenCalled();
  });

  it("после подтверждения обновляет профиль авторизованного пользователя", async () => {
    useAuthStore.setState({
      accessToken: "token",
      user: null,
      isAuthenticated: true,
      initializing: false,
    });
    vi.mocked(verifyEmail).mockResolvedValue({
      email: "user@example.com",
      is_verified: true,
    });
    vi.mocked(getMe).mockResolvedValue(USER);
    renderPage("/verify-email?token=authorized-token");

    expect(
      await screen.findByText("Email успешно подтвержден!"),
    ).toBeInTheDocument();
    expect(getMe).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState().user).toEqual(USER);
  });

  it("ошибка обновления профиля не мешает успеху подтверждения", async () => {
    useAuthStore.setState({
      accessToken: "token",
      user: null,
      isAuthenticated: true,
      initializing: false,
    });
    vi.mocked(verifyEmail).mockResolvedValue({
      email: "user@example.com",
      is_verified: true,
    });
    vi.mocked(getMe).mockRejectedValue(new Error("profile failed"));
    renderPage("/verify-email?token=profile-fail-token");

    expect(
      await screen.findByText("Email успешно подтвержден!"),
    ).toBeInTheDocument();
  });

  it("401 объясняет недействительность токена", async () => {
    vi.mocked(verifyEmail).mockRejectedValue(
      new ApiError("invalid", 401, null),
    );
    renderPage("/verify-email?token=invalid-token");

    expect(
      await screen.findByText(
        "Токен недействителен или истёк. Запросите новое письмо.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Повторить" }),
    ).toBeNull();
  });

  it("сетевая ошибка даёт кнопку повтора, которая перезапрашивает токен", async () => {
    vi.mocked(verifyEmail)
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({ email: "user@example.com", is_verified: true });
    renderPage("/verify-email?token=retry-token");

    expect(
      await screen.findByText("Сервер недоступен. Попробуйте ещё раз."),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Повторить" }));
    expect(
      await screen.findByText("Email успешно подтвержден!"),
    ).toBeInTheDocument();
    expect(verifyEmail).toHaveBeenCalledTimes(2);
  });
});

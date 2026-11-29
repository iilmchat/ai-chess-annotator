/** KI-074: сброс пароля по токену — отсутствие токена, валидация и редирект. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, resetPassword } from "../api";
import { useAuthStore } from "../stores/authStore";
import ResetPasswordPage from "./ResetPasswordPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, resetPassword: vi.fn() };
});

function renderPage(path = "/reset-password?token=token-1") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/login" element={<div>login-route</div>} />
        <Route path="/forgot-password" element={<div>forgot-route</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function fill(password: string, confirmation: string) {
  if (password) {
    await userEvent.type(screen.getByLabelText("Новый пароль"), password);
  }
  if (confirmation) {
    await userEvent.type(
      screen.getByLabelText("Повторите пароль"),
      confirmation,
    );
  }
}

beforeEach(() => {
  useAuthStore.setState({
    accessToken: null,
    user: null,
    isAuthenticated: false,
    initializing: false,
  });
});

describe("ResetPasswordPage", () => {
  it("без токена показывает ошибку и ссылки", () => {
    renderPage("/reset-password");
    expect(
      screen.getByText(
        "Ссылка недействительна: в ней нет токена. Запросите новое письмо.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Запросить новое письмо" })).toHaveAttribute(
      "href",
      "/forgot-password",
    );
    expect(screen.getByRole("link", { name: "Вернуться ко входу" })).toHaveAttribute(
      "href",
      "/login",
    );
  });

  it("короткий пароль не отправляется", async () => {
    renderPage();
    await fill("short", "short");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Пароль должен быть не короче 8 символов.",
    );
    expect(resetPassword).not.toHaveBeenCalled();
  });

  it("несовпадение паролей не отправляется", async () => {
    renderPage();
    await fill("password123", "password456");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Пароли не совпадают.");
    expect(resetPassword).not.toHaveBeenCalled();
  });

  it("успешно сбрасывает пароль и ведёт на /login", async () => {
    vi.mocked(resetPassword).mockResolvedValue({ detail: "ok" });
    useAuthStore.setState({
      accessToken: "old-token",
      user: null,
      isAuthenticated: true,
      initializing: false,
    });
    renderPage();

    await fill("password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));

    expect(resetPassword).toHaveBeenCalledWith("token-1", "password123");
    expect(await screen.findByText("login-route")).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBeNull();
  });

  it("401 объясняет, что ссылка уже использована", async () => {
    vi.mocked(resetPassword).mockRejectedValue(
      new ApiError("invalid token", 401, null),
    );
    renderPage();
    await fill("password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Ссылка недействительна или уже использована. Запросите новое письмо.",
    );
  });

  it("прочая ошибка показывается как есть", async () => {
    vi.mocked(resetPassword).mockRejectedValue(new Error("network"));
    renderPage();
    await fill("password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("network");
  });
});

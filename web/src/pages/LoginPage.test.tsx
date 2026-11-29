/** KI-074: вход/регистрация — клиентская валидация и ошибки API. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, loginUser, registerUser } from "../api";
import LoginPage from "./LoginPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, loginUser: vi.fn(), registerUser: vi.fn() };
});

function HomeRoute() {
  return <div>home-route</div>;
}

function renderLogin(initialEntry: string | { pathname: string; state?: unknown } = "/login") {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<HomeRoute />} />
        <Route path="/history" element={<div>history-route</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function fill(email: string, password: string) {
  if (email) {
    await userEvent.type(screen.getByLabelText("Email"), email);
  }
  if (password) {
    await userEvent.type(screen.getByLabelText("Пароль"), password);
  }
}

beforeEach(() => {
  vi.mocked(loginUser).mockResolvedValue({
    access_token: "token",
    token_type: "bearer",
    expires_in: 900,
    user: {
      id: 1,
      email: "user@example.com",
      level: "club",
      role: "user",
      tier: "free",
      is_active: true,
      is_verified: true,
      created_at: "2026-01-01T00:00:00Z",
    },
  });
});

describe("LoginPage", () => {
  it("рендерит форму входа с вкладками", () => {
    renderLogin();
    expect(screen.getByRole("heading", { name: "Вход в ChessAnnotator" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Вход" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Регистрация" })).toHaveAttribute(
      "aria-selected",
      "false",
    );
  });

  it("пустая форма показывает ошибку и не вызывает API", async () => {
    renderLogin();
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Заполните email и пароль.",
    );
    expect(loginUser).not.toHaveBeenCalled();
  });

  it("вход отправляет нормализованный email и переходит на главную", async () => {
    renderLogin();
    await fill("  user@example.com  ", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(loginUser).toHaveBeenCalledWith("user@example.com", "password123");
    expect(await screen.findByText("home-route")).toBeInTheDocument();
  });

  it("регистрация требует пароль не короче 8 символов", async () => {
    renderLogin();
    await userEvent.click(screen.getByRole("tab", { name: "Регистрация" }));
    await fill("user@example.com", "short");
    await userEvent.click(screen.getByRole("button", { name: "Создать аккаунт" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Пароль должен быть не короче 8 символов.",
    );
    expect(registerUser).not.toHaveBeenCalled();
  });

  it("регистрация сначала создаёт аккаунт, затем логинит", async () => {
    vi.mocked(registerUser).mockResolvedValue({
      id: 1,
      email: "user@example.com",
      level: "club",
      role: "user",
      tier: "free",
      is_active: true,
      is_verified: false,
      created_at: "2026-01-01T00:00:00Z",
    });
    renderLogin();
    await userEvent.click(screen.getByRole("tab", { name: "Регистрация" }));
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Создать аккаунт" }));

    expect(registerUser).toHaveBeenCalledWith(
      "user@example.com",
      "password123",
    );
    expect(loginUser).toHaveBeenCalledWith("user@example.com", "password123");
    expect(await screen.findByText("home-route")).toBeInTheDocument();
  });

  it("показывает неверные учётные данные", async () => {
    vi.mocked(loginUser).mockRejectedValue(
      new ApiError("invalid", 401, "invalid_credentials"),
    );
    renderLogin();
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Неверный email или пароль.",
    );
  });

  it("переводит email_taken в понятное сообщение", async () => {
    vi.mocked(registerUser).mockRejectedValue(
      new ApiError("taken", 409, "email_taken"),
    );
    renderLogin();
    await userEvent.click(screen.getByRole("tab", { name: "Регистрация" }));
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Создать аккаунт" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Этот email уже зарегистрирован.",
    );
  });

  it("распознаёт отключённый аккаунт по коду", async () => {
    vi.mocked(loginUser).mockRejectedValue(
      new ApiError("inactive", 403, "inactive_user"),
    );
    renderLogin();
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Аккаунт отключён администратором.",
    );
  });

  it("распознаёт отключённый аккаунт по тексту 403", async () => {
    vi.mocked(loginUser).mockRejectedValue(
      new ApiError("user is disabled", 403, null),
    );
    renderLogin();
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Аккаунт отключён администратором.",
    );
  });

  it("показывает session_expired", async () => {
    vi.mocked(loginUser).mockRejectedValue(
      new ApiError("expired", 401, "session_expired"),
    );
    renderLogin();
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Сессия истекла. Войдите снова.",
    );
  });

  it("показывает detail ответа API для неизвестного кода", async () => {
    vi.mocked(loginUser).mockRejectedValue(
      new ApiError("Внутренняя ошибка", 500, "boom"),
    );
    renderLogin();
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Внутренняя ошибка",
    );
  });

  it("показывает сообщение обычной ошибки", async () => {
    vi.mocked(loginUser).mockRejectedValue(new Error("offline"));
    renderLogin();
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("offline");
  });

  it("после сброса пароля показывает успешный баннер", () => {
    renderLogin({ pathname: "/login", state: { passwordReset: true } });
    expect(screen.getByRole("status")).toHaveTextContent(
      "Пароль обновлён. Войдите с новым паролем.",
    );
  });

  it("возвращает на исходный маршрут из state.from", async () => {
    renderLogin({ pathname: "/login", state: { from: { pathname: "/history" } } });
    await fill("user@example.com", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByText("history-route")).toBeInTheDocument();
  });

  it("переключение вкладок сбрасывает ошибку", async () => {
    renderLogin();
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(screen.getByRole("alert")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Регистрация" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText("Не короче 8 символов")).toBeInTheDocument();
  });
});

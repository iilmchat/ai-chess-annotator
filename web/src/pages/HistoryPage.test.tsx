/** KI-074: история партий — loading, пустое состояние, список и проверка email. */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, getMe, listGames } from "../api";
import { useAuthStore } from "../stores/authStore";
import type { AuthUser, GameListItem } from "../types";
import HistoryPage from "./HistoryPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, getMe: vi.fn(), listGames: vi.fn() };
});

const VERIFIED_USER: AuthUser = {
  id: 1,
  email: "user@example.com",
  level: "club",
  role: "user",
  tier: "free",
  is_active: true,
  is_verified: true,
  created_at: "2026-01-01T00:00:00Z",
};

const UNVERIFIED_USER: AuthUser = {
  ...VERIFIED_USER,
  is_verified: false,
};

const GAMES: GameListItem[] = [
  {
    id: "1",
    white: "Карпов",
    black: "Каспаров",
    event: "Матч",
    level: "gm",
    created_at: "2026-01-02T10:00:00Z",
  },
  {
    id: "2",
    white: null,
    black: null,
    event: null,
    level: "club",
    created_at: "2026-01-03T11:00:00Z",
  },
];

function renderHistory() {
  return render(
    <MemoryRouter initialEntries={["/history"]}>
      <Routes>
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/analysis/:id" element={<div>analysis-route</div>} />
        <Route path="/login" element={<div>login-route</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

function signIn(user: AuthUser) {
  useAuthStore.setState({
    accessToken: "token",
    user,
    isAuthenticated: true,
    initializing: false,
  });
}

beforeEach(() => {
  // Безопасный дефолт: после сброса сессии история может перезагрузиться.
  vi.mocked(listGames).mockResolvedValue([]);
  useAuthStore.setState({
    accessToken: null,
    user: null,
    isAuthenticated: false,
    initializing: false,
  });
});

describe("HistoryPage", () => {
  it("показывает skeleton, пока список не загружен", () => {
    signIn(VERIFIED_USER);
    vi.mocked(listGames).mockReturnValue(new Promise<GameListItem[]>(() => undefined));
    renderHistory();
    expect(screen.getByRole("status")).toHaveAttribute(
      "aria-label",
      "Загрузка…",
    );
  });

  it("пустая история показывает приглашение начать анализ", async () => {
    signIn(VERIFIED_USER);
    vi.mocked(listGames).mockResolvedValue([]);
    renderHistory();
    expect(
      await screen.findByText(
        "Пока нет разобранных партий. Начните с анализа на главной.",
      ),
    ).toBeInTheDocument();
    expect(listGames).toHaveBeenCalledTimes(1);
  });

  it("рендерит список партий и открывает разбор по клику", async () => {
    signIn(VERIFIED_USER);
    vi.mocked(listGames).mockResolvedValue(GAMES);
    renderHistory();

    expect(await screen.findByText("Карпов")).toBeInTheDocument();
    expect(screen.getByText("Каспаров")).toBeInTheDocument();
    expect(screen.getByText("Матч")).toBeInTheDocument();
    expect(screen.getByText("Гроссмейстер")).toBeInTheDocument();
    // null-поля заменяются прочерком.
    expect(screen.getAllByText("—")).toHaveLength(3);

    const rows = screen.getAllByRole("link");
    await userEvent.click(rows[0]);
    expect(screen.getByText("analysis-route")).toBeInTheDocument();
  });

  it("открывает разбор по Enter с клавиатуры", async () => {
    signIn(VERIFIED_USER);
    vi.mocked(listGames).mockResolvedValue(GAMES);
    renderHistory();
    const rows = await screen.findAllByRole("link");
    rows[1].focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByText("analysis-route")).toBeInTheDocument();
  });

  it("показывает ошибку загрузки истории", async () => {
    signIn(VERIFIED_USER);
    vi.mocked(listGames).mockRejectedValue(new Error("нет сети"));
    renderHistory();
    expect(await screen.findByRole("alert")).toHaveTextContent("нет сети");
  });

  it("неподтверждённый пользователь не запрашивает историю", async () => {
    signIn(UNVERIFIED_USER);
    renderHistory();

    expect(
      await screen.findByText("Подтвердите email, чтобы увидеть историю"),
    ).toBeInTheDocument();
    expect(listGames).not.toHaveBeenCalled();
  });

  it("повторная проверка email показывает, что подтверждения нет", async () => {
    signIn(UNVERIFIED_USER);
    vi.mocked(getMe).mockResolvedValue(UNVERIFIED_USER);
    renderHistory();

    await userEvent.click(await screen.findByRole("button", { name: "Проверить" }));
    expect(
      await screen.findByRole("status"),
    ).toHaveTextContent("Email пока не подтверждён");
    expect(getMe).toHaveBeenCalledTimes(1);
    expect(listGames).not.toHaveBeenCalled();
  });

  it("после подтверждения email история загружается автоматически", async () => {
    signIn(UNVERIFIED_USER);
    vi.mocked(getMe).mockResolvedValue(VERIFIED_USER);
    vi.mocked(listGames).mockResolvedValue(GAMES);
    renderHistory();

    await userEvent.click(await screen.findByRole("button", { name: "Проверить" }));
    expect(await screen.findByText("Карпов")).toBeInTheDocument();
    expect(listGames).toHaveBeenCalledTimes(1);
  });

  it("401 при проверке email сбрасывает сессию и ведёт на /login", async () => {
    signIn(UNVERIFIED_USER);
    vi.mocked(getMe).mockRejectedValue(new ApiError("unauthorized", 401, "unauthorized"));
    renderHistory();

    await userEvent.click(await screen.findByRole("button", { name: "Проверить" }));
    expect(await screen.findByText("login-route")).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBeNull();
  });

  it("ошибка проверки email (не 401) показывается баннером", async () => {
    signIn(UNVERIFIED_USER);
    vi.mocked(getMe).mockRejectedValue(new Error("timeout"));
    renderHistory();

    await userEvent.click(await screen.findByRole("button", { name: "Проверить" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("timeout");
  });

  it("кнопка «Выйти» очищает сессию и уводит на /login", async () => {
    signIn(UNVERIFIED_USER);
    renderHistory();

    await userEvent.click(
      await screen.findByRole("button", { name: "Выйти" }),
    );
    expect(screen.getByText("login-route")).toBeInTheDocument();
    expect(useAuthStore.getState().user).toBeNull();
  });

  it("кнопка «Обновить» перезапрашивает список", async () => {
    signIn(VERIFIED_USER);
    vi.mocked(listGames).mockResolvedValue(GAMES);
    renderHistory();

    await screen.findByText("Карпов");
    await userEvent.click(screen.getByRole("button", { name: "Обновить" }));
    await waitFor(() => expect(listGames).toHaveBeenCalledTimes(2));
  });

  it("admin без подтверждения email видит историю (служебная роль)", async () => {
    signIn({ ...UNVERIFIED_USER, role: "admin" });
    vi.mocked(listGames).mockResolvedValue([]);
    renderHistory();

    expect(
      await screen.findByText(
        "Пока нет разобранных партий. Начните с анализа на главной.",
      ),
    ).toBeInTheDocument();
    expect(listGames).toHaveBeenCalledTimes(1);
  });
});

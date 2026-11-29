/** KI-074: профиль — формы имени/уровня, пароля и подписки. */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  changePassword,
  createCheckoutSession,
  createPortalSession,
  updateProfile,
} from "../api";
import { useAuthStore } from "../stores/authStore";
import type { AuthUser } from "../types";
import ProfilePage from "./ProfilePage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return {
    ...actual,
    changePassword: vi.fn(),
    createCheckoutSession: vi.fn(),
    createPortalSession: vi.fn(),
    updateProfile: vi.fn(),
  };
});

const USER: AuthUser = {
  id: 1,
  email: "user@example.com",
  level: "club",
  role: "user",
  tier: "free",
  is_active: true,
  is_verified: true,
  display_name: "Иван",
  created_at: "2026-01-01T00:00:00Z",
};

function signIn(user: AuthUser = USER) {
  useAuthStore.setState({
    accessToken: "token",
    user,
    isAuthenticated: true,
    initializing: false,
  });
}

async function fillPasswords(current: string, next: string, confirm: string) {
  if (current) {
    await userEvent.type(screen.getByLabelText("Текущий пароль"), current);
  }
  if (next) {
    await userEvent.type(screen.getByLabelText("Новый пароль"), next);
  }
  if (confirm) {
    await userEvent.type(
      screen.getByLabelText("Повторите новый пароль"),
      confirm,
    );
  }
}

beforeEach(() => {
  signIn();
});

describe("ProfilePage", () => {
  it("рендерит форму профиля, подписки и смены пароля", () => {
    render(<ProfilePage />);

    expect(screen.getByRole("heading", { name: "Профиль" })).toBeInTheDocument();
    expect(screen.getByText("user@example.com")).toBeInTheDocument();
    expect(screen.getByLabelText("Имя")).toHaveValue("Иван");
    expect(screen.getByLabelText("Предпочитаемый уровень")).toHaveValue("club");
    expect(screen.getByTestId("subscription-tier")).toHaveTextContent(
      "Текущий тариф: Free",
    );
    expect(screen.getByTestId("profile-upgrade")).toBeInTheDocument();
    expect(screen.getByLabelText("Текущий пароль")).toBeInTheDocument();
  });

  it("без профиля ничего не рендерит", () => {
    useAuthStore.setState({
      accessToken: null,
      user: null,
      isAuthenticated: false,
      initializing: false,
    });
    const { container } = render(<ProfilePage />);
    expect(container).toBeEmptyDOMElement();
  });

  it("сохраняет только уровень, если имя не правили", async () => {
    vi.mocked(updateProfile).mockResolvedValue({ ...USER, level: "club" });
    render(<ProfilePage />);

    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    await waitFor(() =>
      expect(updateProfile).toHaveBeenCalledWith({ level: "club" }),
    );
    expect(await screen.findByTestId("profile-saved")).toHaveTextContent(
      "Профиль сохранён.",
    );
  });

  it("отправляет изменённое имя и уровень и обновляет store", async () => {
    const updated = { ...USER, display_name: "Мария", level: "gm" as const };
    vi.mocked(updateProfile).mockResolvedValue(updated);
    render(<ProfilePage />);

    const name = screen.getByLabelText("Имя");
    await userEvent.clear(name);
    await userEvent.type(name, "  Мария  ");
    await userEvent.selectOptions(
      screen.getByLabelText("Предпочитаемый уровень"),
      "gm",
    );
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));

    await waitFor(() =>
      expect(updateProfile).toHaveBeenCalledWith({
        display_name: "Мария",
        level: "gm",
      }),
    );
    expect(await screen.findByTestId("profile-saved")).toBeInTheDocument();
    expect(useAuthStore.getState().user).toMatchObject({
      display_name: "Мария",
      level: "gm",
    });
    expect(screen.getByLabelText("Имя")).toHaveValue("Мария");
  });

  it("не отправляет пустое имя (backend трактует его как ошибку)", async () => {
    vi.mocked(updateProfile).mockResolvedValue({ ...USER, display_name: null });
    render(<ProfilePage />);

    const name = screen.getByLabelText("Имя");
    await userEvent.clear(name);
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));

    await waitFor(() =>
      expect(updateProfile).toHaveBeenCalledWith({ level: "club" }),
    );
  });

  it("показывает ошибку сохранения профиля", async () => {
    vi.mocked(updateProfile).mockRejectedValue(new Error("patch failed"));
    render(<ProfilePage />);

    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("patch failed");
  });

  it("пароль короче 8 символов не отправляется", async () => {
    render(<ProfilePage />);
    await fillPasswords("oldpassword", "short", "short");
    await userEvent.click(screen.getByRole("button", { name: "Сменить пароль" }));

    expect(screen.getByTestId("password-error")).toHaveTextContent(
      "Пароль должен быть не короче 8 символов.",
    );
    expect(changePassword).not.toHaveBeenCalled();
  });

  it("несовпадающие пароли не отправляются", async () => {
    render(<ProfilePage />);
    await fillPasswords("oldpassword", "password123", "password456");
    await userEvent.click(screen.getByRole("button", { name: "Сменить пароль" }));

    expect(screen.getByTestId("password-error")).toHaveTextContent(
      "Пароли не совпадают.",
    );
    expect(changePassword).not.toHaveBeenCalled();
  });

  it("успешно меняет пароль и очищает поля", async () => {
    vi.mocked(changePassword).mockResolvedValue(undefined);
    render(<ProfilePage />);
    await fillPasswords("oldpassword", "password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сменить пароль" }));

    expect(await screen.findByTestId("password-changed")).toHaveTextContent(
      "Пароль изменён.",
    );
    expect(changePassword).toHaveBeenCalledWith("oldpassword", "password123");
    expect(screen.getByLabelText("Новый пароль")).toHaveValue("");
    expect(screen.getByLabelText("Повторите новый пароль")).toHaveValue("");
  });

  it("401 при смене пароля объясняет неверный текущий пароль", async () => {
    vi.mocked(changePassword).mockRejectedValue(
      new ApiError("invalid", 401, "invalid_credentials"),
    );
    render(<ProfilePage />);
    await fillPasswords("wrongpassword", "password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сменить пароль" }));

    expect(await screen.findByTestId("password-error")).toHaveTextContent(
      "Текущий пароль неверен.",
    );
  });

  it("422 при смене пароля трактуется как слишком короткий", async () => {
    vi.mocked(changePassword).mockRejectedValue(new ApiError("bad", 422, null));
    render(<ProfilePage />);
    await fillPasswords("oldpassword", "password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сменить пароль" }));

    expect(await screen.findByTestId("password-error")).toHaveTextContent(
      "Пароль должен быть не короче 8 символов.",
    );
  });

  it("прочая ошибка смены пароля показывается как есть", async () => {
    vi.mocked(changePassword).mockRejectedValue(new Error("server down"));
    render(<ProfilePage />);
    await fillPasswords("oldpassword", "password123", "password123");
    await userEvent.click(screen.getByRole("button", { name: "Сменить пароль" }));

    expect(await screen.findByTestId("password-error")).toHaveTextContent(
      "server down",
    );
  });

  it("ошибка создания Stripe Checkout показывается в баннере", async () => {
    vi.mocked(createCheckoutSession).mockRejectedValue(new Error("stripe down"));
    render(<ProfilePage />);

    await userEvent.click(screen.getByTestId("profile-upgrade"));
    expect(await screen.findByRole("alert")).toHaveTextContent("stripe down");
  });

  it("успешный Checkout перенаправляет по URL Stripe", async () => {
    // jsdom не поддерживает навигацию: подавляем ожидаемый jsdomError.
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    vi.mocked(createCheckoutSession).mockResolvedValue({
      url: "https://stripe.test/checkout",
    });
    render(<ProfilePage />);

    await userEvent.click(screen.getByTestId("profile-upgrade"));
    await waitFor(() =>
      expect(createCheckoutSession).toHaveBeenCalledTimes(1),
    );
    consoleError.mockRestore();
  });

  it("Pro-тариф показывает управление подпиской и портал", async () => {
    signIn({ ...USER, tier: "pro" });
    vi.mocked(createPortalSession).mockRejectedValue(new Error("portal down"));
    render(<ProfilePage />);

    expect(screen.getByTestId("manage-subscription")).toBeInTheDocument();
    expect(screen.getByTestId("subscription-tier")).toHaveTextContent(
      "Текущий тариф: Pro",
    );
    await userEvent.click(screen.getByTestId("manage-subscription"));
    expect(await screen.findByRole("alert")).toHaveTextContent("portal down");
  });
});

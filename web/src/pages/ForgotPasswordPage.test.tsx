/** KI-074: запрос сброса пароля — валидация, успех и нейтральная ошибка. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { forgotPassword } from "../api";
import ForgotPasswordPage from "./ForgotPasswordPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, forgotPassword: vi.fn() };
});

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/forgot-password"]}>
      <ForgotPasswordPage />
    </MemoryRouter>,
  );
}

describe("ForgotPasswordPage", () => {
  it("пустой email не отправляется", async () => {
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: "Отправить ссылку" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Введите email.");
    expect(forgotPassword).not.toHaveBeenCalled();
  });

  it("отправляет нормализованный email и показывает нейтральный успех", async () => {
    vi.mocked(forgotPassword).mockResolvedValue({ detail: "ok" });
    renderPage();
    await userEvent.type(screen.getByLabelText("Email"), "  user@example.com  ");
    await userEvent.click(screen.getByRole("button", { name: "Отправить ссылку" }));

    expect(forgotPassword).toHaveBeenCalledWith("user@example.com");
    expect(await screen.findByText("Письмо отправлено")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Вернуться ко входу" })).toHaveAttribute(
      "href",
      "/login",
    );
  });

  it("сетевая ошибка не раскрывает существование email", async () => {
    vi.mocked(forgotPassword).mockRejectedValue(new Error("429"));
    renderPage();
    await userEvent.type(screen.getByLabelText("Email"), "user@example.com");
    await userEvent.click(screen.getByRole("button", { name: "Отправить ссылку" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Не удалось отправить запрос. Попробуйте позже.",
    );
  });
});

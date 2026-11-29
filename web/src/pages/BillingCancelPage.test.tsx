/** KI-074: страница отменённой оплаты — нейтральный экран и ссылки. */

import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import BillingCancelPage from "./BillingCancelPage";

describe("BillingCancelPage", () => {
  it("объясняет отмену и ведёт в профиль или на главную", () => {
    render(
      <MemoryRouter initialEntries={["/billing/cancel"]}>
        <BillingCancelPage />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole("heading", { name: "Оплата отменена" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Тариф остался прежним/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "В профиль" })).toHaveAttribute(
      "href",
      "/profile",
    );
    expect(screen.getByRole("link", { name: "На главную" })).toHaveAttribute(
      "href",
      "/",
    );
  });
});
